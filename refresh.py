"""Boadar public feed: curated official source indexes, not a complete radar."""
import datetime as dt, hashlib, json, re, sys, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import urlparse
from urllib.error import HTTPError
from areas import classify

COVERAGE_VERSION=3
GAZETTE_URLS={"BOE":"https://www.boe.es/diario_boe/","BOCM":"https://www.bocm.es/"}

day=dt.datetime.now(ZoneInfo('Europe/Madrid')).date()
MAX=16_000_000
def records(root):
    for k,v in root.items():
        if isinstance(v,dict): yield from records(v)
        elif isinstance(v,list):
            for x in v:
                if isinstance(x,dict): yield from records(x)
    if 'identificador' in root and 'titulo' in root and 'url_pdf' in root: yield root
def parse(body, target):
    data=json.loads(body)
    if str(data['status']['code'])!='200': raise ValueError('Respuesta BOE no válida')
    sumario=data['data']['sumario']
    # The official bulletin metadata must match the queried date.
    meta=sumario['metadatos']
    if meta['fecha_publicacion'] != target.strftime('%Y%m%d'): raise ValueError('Fecha no coincide')
    if not sumario.get('diario'): raise ValueError('Sumario sin diarios')
    for item in records(sumario):
        title=item['titulo']; key=item['identificador']; url=item['url_pdf']
        if isinstance(url,dict): url=url['texto'] if 'texto' in url else url['#text']
        if not re.fullmatch(r'BOE-[AB]-\d{4}-\d{1,8}',key): continue
        p=urlparse(url)
        if p.scheme != 'https' or p.netloc not in ('boe.es','www.boe.es') or not p.path.endswith('/'+key+'.pdf'): continue
        areas,topic=classify(title[:1200],municipal=False)
        if not areas or not topic: continue
        # Never republish free-text metadata: a title can contain personal details.
        yield dict(key=key,title=topic+' · '+', '.join(areas),url=url,day=target.isoformat(),areas=areas,topic=topic,source='BOE')
BOCM='https://www.bocm.es/ultimo-boletin.xml'
def parse_bocm(raw,target):
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper(): raise ValueError('DTD no permitida')
    try: items=ET.fromstring(raw).findall('./channel/item')
    except ET.ParseError as exc: raise ValueError('RSS no válido') from exc
    if not items: raise ValueError('RSS vacío')
    seen=set()
    out=[]
    for item in items:
        url=(item.findtext('link') or '').strip()
        match=re.fullmatch(r'https://(?:www\.)?bocm\.es/bocm-(\d{8})-(\d{1,6})',url)
        if not match: continue
        daystr=match[1]
        seen.add(daystr)
        if daystr!=target.strftime('%Y%m%d'): continue
        areas,topic=classify(' '.join([(item.findtext('title') or ''),(item.findtext('description') or '')])[:12000],municipal=False)
        if areas and topic:
            out.append(dict(key='BOCM-'+daystr+'-'+match[2],title=topic+' · '+', '.join(areas),url=url,day=target.isoformat(),areas=areas,topic=topic,source='BOCM'))
    if target.strftime('%Y%m%d') not in seen: raise ValueError('RSS no corresponde a la fecha solicitada')
    return out

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): return None
def fetch(target):
    return get('https://www.boe.es/datosabiertos/api/boe/sumario/'+target.strftime('%Y%m%d'))
def get(url):
    opener=urllib.request.build_opener(NoRedirect())
    with opener.open(urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'Boadar/1.0'}),timeout=20) as r:
        data=r.read(MAX+1)
        if len(data)>MAX: raise ValueError('Sumario supera tamaño máximo')
        return data
# Good Friday uses the Gregorian Easter date (Meeus/Jones/Butcher).
def easter_sunday(year):
    a=year%19; b,c=divmod(year,100); d,e=divmod(b,4)
    f=(b+8)//25; g=(b-f+1)//3; h=(19*a+b-d-g+15)%30
    i,k=divmod(c,4); l=(32+2*e+2*i-h-k)%7
    m=(a+11*h+22*l)//451; month,dd=divmod(h+l-7*m+114,31)
    return dt.date(year,month,dd+1)

def bocm_no_regular_issue(target):
    return target.weekday()==6 or (target.month,target.day) in ((1,1),(12,25)) or target==easter_sunday(target.year)-dt.timedelta(days=2)

PUBLIC_FIELDS=('key','title','url','day','areas','topic','source','content_hash','baseline')

def inferred_source(r):
    return r.get('source') or ('BOCM' if r['key'].startswith('BOCM-') else 'BOE')

def payload(r):
    # Compare only curated public metadata, never raw personal data. Baseline
    # is ingestion state, not material evidence; it does not create revisions.
    return {**{k:r.get(k) for k in ('key','title','url','day','areas','topic','content_hash')},'source':inferred_source(r)}

def version_rank(r):
    return (r.get('revision',1),r.get('detected_at') or '',r.get('detected') or '',r.get('day') or '',json.dumps(payload(r),sort_keys=True,ensure_ascii=False))

def update(prev, target, request=fetch, request_bocm=None, now=None, collector=None, source_urls=None, request_web=None):
    now=(now or dt.datetime.now(dt.timezone.utc)).isoformat(timespec='seconds')
    # Preserve the old entries on failures. Migrate legacy documents using
    # their publication date as an unknown lower bound, never label them new.
    history=[]
    for r in prev.get('docs',[]):
        history.append({**r,'source':inferred_source(r),'revision':r.get('revision',1),'detected':r.get('detected'), 'detected_at':r.get('detected_at')})
    latest={}
    for r in history:
        if r['key'] not in latest or version_rank(r)>version_rank(latest[r['key']]):
            latest[r['key']]=r
    # A previous v2 scan used a narrower area's classifier. Re-check yesterday
    # with the new matcher, without claiming it was a new publication.
    expanding_scope=bool(prev) and prev.get('coverage_version')!=COVERAGE_VERSION
    def merge(batch, baseline=False):
        changes=0
        for raw in batch:
            r={k:v for k,v in raw.items() if k in PUBLIC_FIELDS}
            old=latest.get(r['key'])
            if old and payload(old)==payload(r): continue
            archival=bool(baseline or r.get('baseline'))
            record={**r,'source':inferred_source(r),'baseline':archival,
                    'detected':None if archival else target.isoformat(),
                    'detected_at':None if archival else now,
                    'revision':old['revision']+1 if old else 1}
            history.append(record)
            latest[r['key']]=record
            changes+=1
        return changes

    oldsources=prev.get('source_states',{})
    sources={}
    def set_source(source,status,outcome,issue=None):
        old=oldsources.get(source,{})
        sources[source]={'status':status,'outcome':outcome,'checked_at':now,
            'last_success':now if issue else old.get('last_success'),
            'last_issue':max(issue.isoformat(),old.get('last_issue') or '') if issue else old.get('last_issue')}
    # Revisit yesterday as well as today's issue: yesterday's late-discovered
    # docs get today's detection date. The short lookback is not complete.
    yesterday=target-dt.timedelta(days=1)
    # v2 verified days only certify the narrower scope, not the new classifier.
    verified=set() if expanding_scope else set(prev.get('boe_verified_days',[]))
    yesterday_status=''
    prior_issue=None
    if expanding_scope or yesterday.isoformat() not in verified:
        try:
            batch=list(parse(request(yesterday),yesterday))
            merge(batch,baseline=expanding_scope); verified.add(yesterday.isoformat()); prior_issue=yesterday
            yesterday_status='; sumario de ayer comprobado'
        except (OSError,ValueError,TypeError,KeyError):
            yesterday_status='; sumario de ayer no confirmado'
    try:
        batch=list(parse(request(target),target))
        changes=merge(batch); verified.add(target.isoformat())
        set_source('BOE','Sumario oficial consultado; coincidencias de título: '+str(len(batch))+yesterday_status,'ok',target)
    except HTTPError as e:
        set_source('BOE','No se pudo confirmar el sumario (HTTP '+str(e.code)+')'+yesterday_status,'error',prior_issue)
    except (OSError,ValueError,TypeError,KeyError):
        set_source('BOE','No se pudo verificar el sumario oficial'+yesterday_status,'error',prior_issue)
    if request_bocm:
        if bocm_no_regular_issue(target):
            set_source('BOCM','No se espera publicación ordinaria hoy; boletines extraordinarios no comprobados','no_regular_issue')
        else:
            try:
                raw=request_bocm()
                try:
                    batch=parse_bocm(raw,target)
                except ValueError:
                    # An accessible previous issue is useful, but never
                    # represents a successful verification of today's issue.
                    batch=parse_bocm(raw,yesterday)
                    merge(batch,baseline=expanding_scope)
                    set_source('BOCM','No se pudo verificar el RSS de hoy; número de ayer comprobado','error',yesterday)
                else:
                    merge(batch)
                    set_source('BOCM','RSS oficial consultado; coincidencias en las descripciones: '+str(len(batch)),'ok',target)
            except (OSError,ValueError,TypeError,KeyError):
                set_source('BOCM','No se pudo verificar el RSS oficial de hoy','error')
    else:
        set_source('BOCM','Fuente no consultada','not_checked')
    scan_state=prev.get('scan_state',{})
    if collector is not None:
        try:
            batch,more_sources,scan_state=collector(prev,target,now,classify,request=request_web)
        except Exception as exc:
            # Keep the gazettes and previous public edition when the collector
            # coordinator fails. Never publish exception text from a source.
            print('No se pudo completar el coordinador de fuentes:',type(exc).__name__,file=sys.stderr)
            for name in (source_urls or {}):
                if name in sources: continue
                set_source(name,'La revisión de fuentes no terminó; se conserva el último resultado correcto','error')
            scan_state=prev.get('scan_state',{})
        else:
            merge(batch)
            sources.update(more_sources)
    else:
        # Preserve state for sources deliberately not consulted (e.g. unit tests).
        for name, old in oldsources.items():
            if name not in sources: sources[name]={**old,'status':'Fuente no consultada en esta ejecución','outcome':'not_checked','checked_at':now}
    statuses={name:s['status'] for name,s in sources.items()}
    new=dict(statuses=statuses,source_states=sources,source_urls={**prev.get('source_urls',{}),**GAZETTE_URLS,**(source_urls or {})},scan_state=scan_state,
        docs=sorted(history,key=lambda r:(r.get('detected') or '',r.get('day') or '',r['key'],version_rank(r)),reverse=True),
        coverage_version=COVERAGE_VERSION,boe_verified_days=sorted(verified)[-30:],day=target.isoformat(),partial=True,status=statuses['BOE'],checked=now)
    new['edition']=hashlib.sha256(json.dumps(new,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:12]
    return new
if __name__=='__main__':
    dest=Path(sys.argv[1] if len(sys.argv)>1 else 'radar-feed.json')
    prev=json.loads(dest.read_text()) if dest.exists() else {}
    from collectors import collect_all, SOURCE_URLS
    new=update(prev,day,request_bocm=lambda:get(BOCM),collector=collect_all,source_urls=SOURCE_URLS)
    temp=dest.with_suffix('.tmp')
    temp.write_text(json.dumps(new,ensure_ascii=False,indent=2)+'\n')
    temp.replace(dest)
