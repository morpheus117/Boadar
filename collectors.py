"""Bounded public official-source metadata checks. No external dependencies.

No raw HTML, PDFs, personal data or applicant lists are included in output.
A successfully parsed index never means its entire underlying archive was reviewed.
"""
from __future__ import annotations
import concurrent.futures, datetime as dt, hashlib, html.parser, json, re, shutil, subprocess
import urllib.request, urllib.error, unicodedata, xml.etree.ElementTree as ET
import socket, ssl, sys
from urllib.parse import urlsplit, urljoin, urlunsplit, parse_qsl, urlencode

AY='https://ayuntamientoboadilladelmonte.org'
COM='https://www.comunidad.madrid'
SOURCE_URLS={
 'Tablón':'https://carpetaciudadano.aytoboadilla.org/eAdmin/Tablon.do?action=verAnuncios',
 'Urbanismo':AY+'/tu-ayuntamiento/servicios-y-areas-municipales/urbanismo',
 'Plenos':AY+'/tu-ayuntamiento/gobierno-municipal/los-plenos/actas-municipales',
 'Junta':AY+'/tu-ayuntamiento/gobierno-municipal/junta-de-gobierno-local',
 'Presupuestos':AY+'/presupuestos-municipales',
 'Noticias municipales':AY+'/boadilla-actualidad/noticias',
 'Transparencia':AY+'/portal-de-transparencia',
 'Movilidad municipal':AY+'/tu-ayuntamiento/servicios-y-areas-municipales/movilidad',
 'EMSV':'https://www.emsv.es/Vivienda/enCurso.html',
 'Ambiente':COM+'/medio-ambiente/documentos-fase-consultas-evaluacion-ambiental-estrategica',
 'Comunidad de Madrid':COM+'/hemeroteca?qt=Boadilla%20del%20Monte',
 'PLACSP':'https://contrataciondelsectorpublico.gob.es/sindicacion/sindicacion_643/licitacionesPerfilesContratanteCompleto3.atom',
 'Madrid (contratación)':'https://contratos-publicos.comunidad.madrid/feed/licitaciones2',
 'Sumarios BOCM':'https://www.bocm.es/sumarios.rss',
}
MOBILITY_REGULATIONS=AY+'/tu-ayuntamiento/normativa?tema=193&tipo=All'
EXTRA={
 'Movilidad municipal':[MOBILITY_REGULATIONS],
 'Urbanismo':[AY+'/gestion-urbanistica'],
 'Plenos':[AY+'/acuerdos-de-pleno',AY+'/tu-ayuntamiento/gobierno-municipal/los-plenos/orden-del-dia'],
 'Transparencia':[AY+'/informacion-publica',AY+'/informacion-juridica',AY+'/informacion-economica'],
 'Ambiente':[COM+'/transparencia/normativa-planificacion/expediente-consulta-exposicion-publica',COM+'/medio-ambiente/documentos-tramitacion-planeamiento'],
}
MUNICIPAL_HOSTS={'ayuntamientoboadilladelmonte.org','www.ayuntamientoboadilladelmonte.org'}
HOSTS=MUNICIPAL_HOSTS|{'carpetaciudadano.aytoboadilla.org','emsv.es','www.emsv.es','www.comunidad.madrid','comunidad.madrid',
'contratos-publicos.comunidad.madrid','www.contratos-publicos.comunidad.madrid','contrataciondelsectorpublico.gob.es','contrataciondelestado.es','agregacion.contrataciondelsectorpublico.gob.es','www.bocm.es','bocm.es'}
MAX_BYTES=32_000_000
STOP=re.compile(r'\b(?:oposicion|oposiciones|aspirantes|excluidos|admitidos|empadronamiento|notificacion individual|sancion|expediente sancionador|lista nominal|datos personales|deudores|beneficiarios|curriculum|proceso selectivo|concurso general de meritos|bolsa de empleo|convocatoria de empleo|nombramiento|recursos humanos)\b')
MONTHS={x:i+1 for i,x in enumerate('enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split())}
def norm(t): return ''.join(c for c in unicodedata.normalize('NFD',t.casefold()) if not unicodedata.combining(c))
def clean(t): return ' '.join(t.split())
def sha(t): return hashlib.sha256(t.encode()).hexdigest()
def url_ok(u):
 try:
  p=urlsplit(u)
  return p.scheme=='https' and p.hostname in HOSTS and not p.username and not p.password and p.port in (None,443)
 except ValueError:return False
def canonical(url,base=None):
 u=urljoin(base or '',url)
 if not url_ok(u): return None
 p=urlsplit(u); host=p.hostname
 # Preserve only public source identifiers, not tracking or session data.
 if host in MUNICIPAL_HOSTS: host='ayuntamientoboadilladelmonte.org'
 if host in ('www.emsv.es','emsv.es'):host='www.emsv.es'
 if host in ('comunidad.madrid','www.comunidad.madrid'):host='www.comunidad.madrid'
 q=[]
 for k,v in parse_qsl(p.query,keep_blank_values=False):
  if k in ('action','id','idEvl','uri','VersionId','qt','page','items_per_page') and len(v)<=300 and re.fullmatch(r'[\w .:/%+\-=]+',v):q.append((k,v))
 return urlunsplit(('https',host,p.path or '/',urlencode(q), ''))
class SafeRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,r,fp,code,msg,headers,newurl):
  if not url_ok(newurl):raise ValueError('Redirección no oficial')
  return super().redirect_request(r,fp,code,msg,headers,newurl)
def fetch(url):
 if not url_ok(url):raise ValueError('Dominio fuera de alcance')
 with urllib.request.build_opener(SafeRedirect()).open(urllib.request.Request(url,headers={'User-Agent':'Boadar/1.0','Accept':'*/*'}),timeout=12) as r:
  data=r.read(MAX_BYTES+1)
 if len(data)>MAX_BYTES or not data:raise ValueError('Tamaño fuera de límite o respuesta vacía')
 return data

# Small robust HTML tree for known official index pages; no scripts are executed.
VOID=set('area base br col embed hr img input link meta param source track wbr'.split())
class Node:
 def __init__(self,tag='',attrs=None,parent=None):self.tag=tag;self.attrs=dict(attrs or []);self.parent=parent;self.children=[]
 def walk(self,tag=None):
  for c in self.children:
   if isinstance(c,Node):
    if tag is None or c.tag==tag:yield c
    yield from c.walk(tag)
 def text(self):
  if self.tag in ('script','style','noscript','svg'):return ''
  return clean(' '.join(c.text() if isinstance(c,Node) else c for c in self.children))
 def has_class(self,token):return token in self.attrs.get('class','').split()
 def nearest(self,func):
  p=self.parent
  while p:
   if func(p):return p
   p=p.parent
  return None
class Tree(html.parser.HTMLParser):
 def __init__(self,data):
  super().__init__(convert_charrefs=True); self.root=Node(); self.stack=[self.root]
  try:s=data.decode('utf8')
  except UnicodeDecodeError:s=data.decode('windows-1252',errors='replace')
  self.feed(s)
 def handle_starttag(self,tag,attrs):
  if tag in ('li','tr','td','th','p') and self.stack[-1].tag==tag:self.stack.pop()
  n=Node(tag,attrs,self.stack[-1]);self.stack[-1].children.append(n)
  if tag not in VOID:self.stack.append(n)
 def handle_startendtag(self,tag,attrs):
  n=Node(tag,attrs,self.stack[-1]);self.stack[-1].children.append(n)
 def handle_endtag(self,tag):
  for i in range(len(self.stack)-1,0,-1):
   if self.stack[i].tag==tag:self.stack=self.stack[:i];return
 def handle_data(self,data): self.stack[-1].children.append(data)
def date_text(t):
 s=norm(t)
 for pattern in [r'\b(20\d\d)[-/](\d\d)[-/](\d\d)\b',r'\b(\d{1,2})/(\d{1,2})/(20\d\d)\b',r'\b(\d{1,2}) de ([a-z]+) de (20\d\d)\b']:
  m=re.search(pattern,s)
  if not m:continue
  try:
   if len(m[1])==4:return dt.date(int(m[1]),int(m[2]),int(m[3]))
   return dt.date(int(m[3]),MONTHS[m[2]] if m[2] in MONTHS else int(m[2]),int(m[1]))
  except (ValueError,KeyError):pass
 return None
def dated(s): 
 d=date_text(s)
 return d.isoformat() if d else None

STAGES=(
 ('Rectificación',r'\brectificaci\w*|correccion de errores'),
 ('Información pública',r'\binformacion publica\b|\bexposicion publica\b'),
 ('Aprobación definitiva',r'\baprobacion definitiva\b'),
 ('Aprobación inicial',r'\baprobacion inicial\b'),
 ('Resultados de sorteo',r'\bresultados? del sorteo\b|\badjudicadas? por sorteo\b'),
 ('Adjudicación',r'\badjudicaci\w*'),
 ('Licitación',r'\blicitaci\w*'),
 ('Estudio ambiental',r'\bestudio ambiental\b|\bevaluacion ambiental\b'),
 ('Plan especial',r'\bplan especial\b'),
 ('Obras',r'\bobras?\b'),
)
def row(source,url,title,classify,municipal=False,day=None,evidence='',force_topic=None,scope='Índice público',classification_text=None):
 # Only topical fixed labels. Navigation pages and individually targeted
 # employment/administrative postings are not emitted.
 title=clean(title)
 if not title or STOP.search(norm(title)):return None
 areas,topic=classify(classification_text or title,municipal)
 if not topic and force_topic:topic=force_topic;areas=areas or ['Todo el municipio']
 if not topic:return None
 u=canonical(url)
 if not u:return None
 label=next((label for label,pat in STAGES if re.search(pat,norm(title))),None)
 return {'key':'WEB-'+sha(source+'|'+u)[:20],'source':source,'url':u,'title':(label+' · ' if label else '')+topic+' · '+', '.join(areas),
    'day':day,'areas':areas,'topic':topic,'content_hash':sha(json.dumps([norm(title),day,areas,topic,evidence,scope],ensure_ascii=False))}

def xml_root(raw):
 if b'<!DOCTYPE' in raw[:8192].upper() or b'<!ENTITY' in raw[:8192].upper():raise ValueError('XML no seguro')
 return ET.fromstring(raw)
def localname(x):return x.tag.rsplit('}',1)[-1]
def first_text(node,name):
 return next((clean(x.text or '') for x in node.iter() if localname(x)==name and clean(x.text or '')),'')
def parse_feed(source,url,raw,classify):
 root=xml_root(raw);entries=[n for n in root.iter() if localname(n) in ('entry','item')]
 if not entries:raise ValueError('Feed sin entradas verificables')
 out=[];dates=[];usable=0
 for e in entries:
  title=first_text(e,'title')
  if not title:continue
  link=next((x.get('href') or clean(x.text or '') for x in e if localname(x)=='link' and (x.get('rel') in ('alternate',None)) and (x.get('href') or clean(x.text or ''))),'')
  if not canonical(link,url):continue
  usable+=1
  published=first_text(e,'pubDate') or first_text(e,'published')
  updated=first_text(e,'updated')
  date=published or updated
  # 'updated' is a feed freshness marker, not a publication date.
  d=dated(date[:10] if re.match(r'^20\d\d-\d\d-\d\dT',date) else date)
  if not d:
   try:
    from email.utils import parsedate_to_datetime
    if date:d=parsedate_to_datetime(date).date().isoformat()
   except (ValueError,TypeError):pass
  if d:dates.append(d)
  pubday=d if published else None
  if source=='Sumarios BOCM':
   # RSS description is official public metadata; use only for match, not output.
   desc=first_text(e,'description')[:16000]
   x=row(source,urljoin(url,link),title+' '+desc,classify,day=pubday,evidence=sha(norm(desc)),scope='Descripción RSS')
  else:
   # Contract titles and authority/municipality fields only, never party names or IDs.
   authority=' '.join(first_text(e,name) for name in ('ContractFolderID','ContractFolderStatusCode'))
   scope=[]
   for node in e.iter():
    if localname(node) in ('RealizedLocation','LocatedContractingParty'):
     scope.extend(first_text(node,n) for n in ('CityName','Name'))
   authority_scope=' '.join(scope)
   summary=first_text(e,'summary')[:1000]
   # summary includes title and contracting authority; avoid storing raw details or NIFs.
   x=row(source,urljoin(url,link),title,classify,day=pubday,evidence=sha(norm(authority+' '+summary+' '+' '.join(sorted(set(clean(x.text or '') for x in e.iter() if localname(x) in ('DocumentTypeCode','IssueDate')))))),classification_text=title+' '+summary+' '+authority_scope,scope='Ficha/estado Atom')
  if x:out.append(x)
 if not usable:raise ValueError('Entradas sin enlaces válidos')
 return out,usable,max(dates,default=None)

def pdf_excerpt(url,request):
 if not shutil.which('pdftotext'):raise ValueError('pdftotext no disponible')
 data=request(url)
 if not data.startswith(b'%PDF') or len(data)>10_000_000:raise ValueError('PDF no válido o demasiado grande')
 res=subprocess.run(['pdftotext','-f','1','-l','6','-','-'],input=data,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=12,check=True)
 t=clean(res.stdout.decode('utf8','replace'))
 if len(t)<100:raise ValueError('Texto PDF insuficiente')
 return t[:30000]

def parse_html(source,url,raw,classify,request,target):
 root=Tree(raw).root;out=[];valid=0;pending=0;candidate=[];dates=[]
 def remember(href,t,day=None,topic=None,stage='Índice público',evidence=''):
  nonlocal valid
  u=canonical(href,url)
  if not u:return
  valid+=1
  if day:dates.append(day)
  x=row(source,u,t,classify,municipal=source not in ('Ambiente','Comunidad de Madrid'),day=day,evidence=evidence,force_topic=topic,scope=stage)
  if x:out.append(x)
 if source=='Tablón':
  for tr in root.walk('tr'):
   cells=[x for x in tr.children if isinstance(x,Node) and x.tag=='td']
   if len(cells)<3:continue
   a=next((a for a in cells[0].walk('a') if re.search(r'Tablon.do\?action=verAnuncio&id=[0-9A-Fa-f]{16}$',a.attrs.get('href',''))),None)
   if not a:continue
   t=cells[1].text();period=cells[2].text()
   period_start=dated(period)
   if period_start:dates.append(period_start)
   remember(a.attrs['href'],t,None,evidence=sha(norm(period)),stage='Metadatos y periodo del tablón')
 elif source=='EMSV':
  # Promotion pages only. Do not fetch, follow, or mirror applicant lists.
  for a in root.walk('a'):
   href=a.attrs.get('href','');u=canonical(href,url)
   if not u or not re.fullmatch(r'/Vivienda/intenCurso/[A-Za-z0-9_-]+\.html',urlsplit(u).path,re.I):continue
   candidate.append((u,a.text()))
  for u,_ in list(dict(candidate).items())[:12]:
   try:
    page=Tree(request(u)).root
    headings=[h.text() for h in page.walk() if h.tag in ('h1','h2','h3') and re.search(r'vivienda|promocion|alquiler',norm(h.text()))]
    title=next((h for h in (n.text() for n in page.walk('h1')) if re.search(r'vivienda|promocion',norm(h))), '') or next((h for h in headings if re.search(r'promocion|\d+\s+vivienda',norm(h))),'')
    if not title:raise ValueError('Promoción sin título')
    # Public milestones only: fold to presence/date, exclude all names and numbers from lists.
    text=page.text()
    milestones=[]
    for a in page.walk('a'):
     at=norm(a.text())
     if 'resultado' in at and 'sorteo' in at:milestones.append(('resultado sorteo',dated(at)))
     elif 'bases' in at and 'promocion' in at:milestones.append(('bases',None))
     elif 'plazo' in at and 'solicitud' in at:milestones.append(('plazo solicitud',dated(at)))
    # The published promotion title is safe to classify; do not retain article contents.
    remember(u,title+(' · Resultados del sorteo' if any(m[0]=='resultado sorteo' for m in milestones) else ''),None,stage='Promoción y hitos publicados',evidence=sha(json.dumps(sorted(set(milestones),key=str))))
   except Exception:pending+=1
 elif source=='Movilidad municipal' and url==MOBILITY_REGULATIONS:
  # First page only, separate cards and explicit publication metadata.
  # No PDF contents or filenames are used as titles; no inferred deadlines.
  for card in root.walk():
   if not card.has_class('node-normativa') or not card.has_class('node-teaser'):continue
   def field(name):
    return next((n for n in card.walk() if n.has_class(name)),None)
   kind=field('field-name-field-tipo-normativa');theme=field('field-name-field-tema-normativa')
   published=field('field-name-field-fecha-normativa');title=field('field-name-title')
   if not all((kind,theme,published,title)) or norm(theme.text())!='tema: movilidad':continue
   date=dated(published.text()) if norm(published.text()).startswith('publicada:') else None
   if not date or date>target.isoformat():continue
   link=next((a for a in title.walk('a') if a.text()),None)
   u=canonical(link.attrs.get('href',''),url) if link else None
   if not u or urlsplit(u).hostname not in MUNICIPAL_HOSTS or not re.fullmatch(r'/sites/default/files/documentos/ordenanzas/[^/]+\.pdf',urlsplit(u).path,re.I):continue
   valid+=1;dates.append(date)
   if norm(kind.text())!='consulta previa':continue
   t=link.text();nt=norm(t)
   if 'ordenanza' not in nt or STOP.search(nt):continue
   label=('Ordenanza de estacionamiento regulado' if 'estacionamiento regulado' in nt else
          'Ordenanza de movilidad y circulación' if re.search(r'\b(?:movilidad|trafico|circulacion)\b',nt) else None)
   if not label:continue
   areas,_=classify(t,True)
   if not areas or areas==['Ámbito no determinado']:areas=['Todo el municipio']
   x=row(source,u,t,lambda *_:(areas,'Movilidad e infraestructuras'),municipal=True,day=date,scope='Consulta previa: índice municipal de normativa')
   if x:
    x['title']='Consulta previa · '+label+' · '+', '.join(areas)
    out.append(x)
 elif source in ('Ambiente','Comunidad de Madrid'):
  for a in root.walk('a'):
   href=a.attrs.get('href','');t=a.text();u=canonical(href,url)
   if not u:continue
   if source=='Ambiente':
    if '/transparencia/' not in urlsplit(u).path or not re.search(r'/transparencia/(?:sia-|\d|informacion-publica|plan-)',urlsplit(u).path):continue
    if not t:continue
    remember(u,t,stage='Índice de expedientes ambientales')
   else:
    if '/noticias/' not in urlsplit(u).path:continue
    # Official regional hemeroteca cards often use an empty overlay link.
    card=a.nearest(lambda p:p.has_class('component-card-item'))
    if card:t=card.text()
    if not t:continue
    remember(u,t,None,stage='Hemeroteca, una página de resultados')
 elif source in ('Plenos','Junta'):
  for a in root.walk('a'):
   u=canonical(a.attrs.get('href',''),url);t=a.text()
   if not u or not urlsplit(u).path.lower().endswith('.pdf') or not re.search(r'pleno|junta de gobierno|orden del dia',norm(t)):continue
   valid+=1;dd=dated(t)
   if dd:dates.append(dd)
   candidate.append((u,t,dd))
  # Most recent official documents, first six pages only. Older whole archive not claimed.
  for u,t,dd in sorted(candidate,key=lambda x:x[2] or '',reverse=True)[:3]:
   try:
    excerpt=pdf_excerpt(u,request)
    # Detect topic/area from the bounded municipal document excerpt; no excerpts retained.
    x=row(source,u,t,classify,municipal=True,day=None,evidence=sha(norm(excerpt)),scope='Primeras seis páginas del acta',classification_text=t+' '+excerpt)
    if x:out.append(x)
   except Exception:pending+=1
  # Even after successful index checks, the remaining documents and pages are unchecked.
  pending+=max(0,len(candidate)-3)
 else:
  # Narrow municipal layout to title-bearing news cards and official content
  # blocks, avoiding menu/navigation-only links.
  for a in root.walk('a'):
   href=a.attrs.get('href','');t=a.text();u=canonical(href,url)
   if not u or not t:continue
   path=urlsplit(u).path
   if '/boadilla-actualidad/noticias/' in path:
    if not a.nearest(lambda p:p.tag in ('h2','h3')):continue
    remember(u,t,stage='Titular municipal')
   elif source=='Noticias municipales':continue
   elif source=='Presupuestos':
    if path in {f'/presupuesto-{target.year}',f'/presupuesto-{target.year+1}'}:remember(u,t,topic='Documentación presupuestaria',stage='Índice presupuestario')
   elif source in ('Urbanismo','Movilidad municipal','Transparencia'):
    if not (a.nearest(lambda p:p.has_class('field-name-body')) or a.nearest(lambda p:p.attrs.get('id')=='block-boadilla-menus-level1-temas')):continue
    if path.lower().endswith('.pdf') or re.search(r'plan|proyecto|urbanismo|informacion-publica|movilidad|contratacion|presupuesto|convenio|ordenacion|acuerdo|licitacion|redes',path,re.I):
     remember(u,t,stage='Enlace/documento del portal municipal')
 if not valid:raise ValueError('Índice sin estructura verificable o sin enlaces válidos')
 return out,valid,max(dates,default=None),pending

def download_result(exc):
 """Fixed transport classes only: never serialize the exception or response."""
 if isinstance(exc,urllib.error.HTTPError):
  return f'http_{exc.code}' if type(exc.code) is int and 100<=exc.code<=599 else 'http_other'
 reason=exc.reason if isinstance(exc,urllib.error.URLError) else exc
 if isinstance(reason,TimeoutError):return 'timeout'
 if isinstance(reason,socket.gaierror):return 'dns'
 if isinstance(reason,ssl.SSLError):return 'tls'
 if isinstance(exc,ValueError):return 'download_invalid'
 return 'download_other'

def collect_all(prev,target,now,classify,request=None,diagnostic=None):
 """Return curated rows, source status map, and safe baseline marker state."""
 if request is None and diagnostic is None:
  diagnostic=lambda line:print(line,file=sys.stderr,flush=True)
 request=request or fetch
 oldstate=prev.get('scan_state',{})
 oldsources=prev.get('source_states',{})
 known={r.get('key') for r in prev.get('docs',[])}
 def collect(item):
  source,base=item;previous=oldstate.get(source,{})
  prevsuccess=bool(previous.get('baseline_ready'));verified_pages=set(previous.get('verified_pages',[]))
  docs=[];valid=0;download_errors=0;index_errors=0;pending=0;latest=None
  pages=[base]+EXTRA.get(source,[])
  def record(attempt,result):
   # Fixed four top-level regional index attempts only; no URLs, bodies or raw errors.
   if diagnostic is not None and source in ('Ambiente','Comunidad de Madrid'):
    diagnostic(f'ATL-001 source={source} host=www.comunidad.madrid checked={now} attempt={attempt} result={result}')
  for attempt,url in enumerate(pages,1):
   try:
    data=request(url)
   except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
    download_errors+=1
    record(attempt,download_result(exc))
    continue
   try:
    if source in ('PLACSP','Madrid (contratación)','Sumarios BOCM'):
     rows,count,issue=parse_feed(source,url,data,classify);npend=0
    else:
     rows,count,issue,npend=parse_html(source,url,data,classify,request,target)
    for x in rows:
     recent_dated_consultation=(url==MOBILITY_REGULATIONS and x.get('day') and
                               (target-dt.timedelta(days=7)).isoformat()<=x['day']<=target.isoformat())
     x['baseline']=x['key'] not in known and not recent_dated_consultation and (sha(url)[:16] not in verified_pages or bool(x.get('day') and x['day']<(target-dt.timedelta(days=7)).isoformat()))
    docs.extend(rows);valid+=count;pending+=npend
    verified_pages.add(sha(url)[:16])
    if issue:latest=max(latest or issue,issue)
    record(attempt,'verified_index')
   except (OSError,ValueError,TypeError,KeyError,ET.ParseError,subprocess.SubprocessError,RecursionError):
    index_errors+=1
    record(attempt,'index_unverified')
  unique={}
  for x in docs:
   # Same public URL may appear in several indices; same source key, once.
   if x['key'] not in unique or (unique[x['key']]['baseline'] and not x['baseline']):unique[x['key']]=x
  established=valid>0
  old=oldsources.get(source,{})
  # A transport failure is not evidence that an official index changed.
  diagnostics=[]
  if download_errors:diagnostics.append('1 página sin descarga válida' if download_errors==1 else f'{download_errors} páginas sin descarga válida')
  if index_errors:diagnostics.append('1 respuesta sin índice verificable' if index_errors==1 else f'{index_errors} respuestas sin índice verificable')
  if not established:
   status='No se pudo verificar la fuente' + ('; '+ '; '.join(diagnostics) if diagnostics else '');outcome='error'
  else:
   scope={'PLACSP':'Primera página Atom nacional, no archivo completo','Madrid (contratación)':'Primera página Atom regional','Sumarios BOCM':'RSS de sumarios (metadatos)','Tablón':'Anuncios visibles y periodos, sin anexos','Plenos':'Índice y hasta 3 documentos recientes por página, primeras 6 páginas','Junta':'Índice y hasta 3 documentos recientes, primeras 6 páginas','Movilidad municipal':'Índice/titulares y consultas previas (primera página), sin anexos','Ambiente':'Índices ambientales, sin anexos','EMSV':'Promociones e hitos, sin listados personales','Comunidad de Madrid':'Hemeroteca oficial, primera página de resultados'}.get(source,'Índice/titulares municipales, sin anexos')
   status=f'{scope}; {valid} entradas leídas, {len(unique)} coincidencias'
   if diagnostics:status+='; '+'; '.join(diagnostics)
   if pending:status+=f'; {pending} documentos o páginas pendientes'
   outcome='partial' # bounded coverage by design; success timestamp records a valid parse
  state={'status':status,'outcome':outcome,'checked_at':now,'last_success':now if established else old.get('last_success'),'last_issue':max(latest or '',old.get('last_issue') or '') or None}
  return list(unique.values()),source,state,{'baseline_ready':prevsuccess or established,'verified_pages':sorted(verified_pages)}
 result=[];states={};scan={}
 with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
  for rows,source,state,base in pool.map(collect,SOURCE_URLS.items()):
   result.extend(rows);states[source]=state;scan[source]=base
 return sorted(result,key=lambda r:r['key']),states,scan
