import datetime as dt, json
from collectors import *
D=dt.date(2026,12,22)
NOW='2026-12-22T21:00:00+00:00'
def rule(text,municipal=False):
 t=norm(text)
 if not municipal and 'boadilla' not in t:return [],None
 if 'vivienda' in t or 'urbanismo' in t or 'plan especial' in t:
  return ['Valenoso'] if 'valenoso' in t else ['Ámbito no determinado'],'Urbanismo y vivienda'
 return [],None
def fixture_tab(period):
 return f'''<html><section id="content"><table><tr><td><a href="./Tablon.do?action=verAnuncio&id=ABCD1234567890AB">Ver</a></td><td>Información pública de vivienda en Valenoso</td><td>Periodo: {period}</td></tr><tr><td><a href="./Tablon.do?action=verAnuncio&id=ABCD1234567890AC">Ver</a></td><td>Admitidos en sorteo de viviendas. Nombre privado: XXX</td><td>Periodo: 22/12/2026</td></tr></table></section></html>'''.encode()
T=SOURCE_URLS['Tablón']
def get1(u):
 if u==T:return fixture_tab('22/12/2026 - 20/01/2027')
 raise OSError('fixture no disponible')
r,s,state=collect_all({},D,NOW,rule,get1)
assert len(r)==1 and r[0]['baseline'] and r[0]['areas']==['Valenoso']
assert 'XXX' not in json.dumps(r) and 'Información pública' not in json.dumps(r)
assert s['Tablón']['last_success']==NOW and s['Junta']['last_success'] is None
prev={'docs':r,'source_states':s,'scan_state':state}
def get2(u):
 if u==T:return fixture_tab('22/12/2026 - 21/01/2027')
 raise OSError('fixture no disponible')
r2,s2,st2=collect_all(prev,D,NOW,rule,get2)
assert r2[0]['key']==r[0]['key'] and r2[0]['content_hash']!=r[0]['content_hash'] and not r2[0]['baseline']
r3,s3,st3=collect_all(prev,D+dt.timedelta(days=1),'2026-12-23T12:00:00+00:00',rule,lambda u:(_ for _ in ()).throw(OSError()))
assert s3['Tablón']['outcome']=='error' and s3['Tablón']['last_success']==NOW and st3['Tablón']['baseline_ready']
assert canonical('https://evil.example/secret') is None
assert canonical('https://www.ayuntamientoboadilladelmonte.org/doc?session=abc')=='https://ayuntamientoboadilladelmonte.org/doc'
feed=b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Construcci\xc3\xb3n de viviendas en Valenoso</title><summary>Ayuntamiento de Boadilla del Monte</summary><link href="https://contrataciondelsectorpublico.gob.es/doc?id=123"/><updated>2026-12-22T10:00:00+01:00</updated></entry><entry><title>Viviendas fuera de Boadilla</title><link href="https://evil.example/x"/><updated>2026-12-22</updated></entry></feed>'''
x,n,day=parse_feed('PLACSP',SOURCE_URLS['PLACSP'],feed,rule)
assert n==1 and len(x)==1 and day=='2026-12-22'
try:parse_feed('PLACSP',SOURCE_URLS['PLACSP'],b'<html>Access denied</html>',rule);raise AssertionError()
except ValueError:pass
page=b'<article><h1>Promoci\xc3\xb3n de viviendas en Valenoso</h1><a href="personal.pdf">Listado resultado del sorteo celebrado el 22/12/2026. Cliente XXX</a></article>'
idx=b'<article><a href="intenCurso/108viviendas.html">Promoci\xc3\xb3n</a></article>'
calls=[]
def emsv(u):calls.append(u);return page
x,n,day,pending=parse_html('EMSV',SOURCE_URLS['EMSV'],idx,rule,emsv,D)
assert n==1 and len(x)==1 and calls==['https://www.emsv.es/Vivienda/intenCurso/108viviendas.html']
assert 'personal.pdf' not in json.dumps(x) and 'XXX' not in json.dumps(x)
print('Source validation, baseline, metadata change, failure freshness, host allowlist, Atom parsing and EMSV minimal metadata: OK')

# ATL-001: distinguish network/download faults from a received invalid index.
A=SOURCE_URLS['Ambiente']; C=SOURCE_URLS['Comunidad de Madrid']
official=b'<main><a href="/transparencia/sia-26123-plan-especial-valenoso">Plan especial de vivienda en Boadilla, Valenoso</a></main>'
def mixed(u):
 if u==A:return official
 if u==EXTRA['Ambiente'][0]:return b'<html>Access denied</html>'
 if u==C:return b'<html>Sin enlaces verificables</html>'
 raise OSError('secret-diagnostic-not-public')
batch,states,scans=collect_all({},D,NOW,rule,mixed)
assert states['Ambiente']['outcome']=='partial' and states['Ambiente']['last_success']==NOW
assert '1 página sin descarga válida' in states['Ambiente']['status']
assert '1 respuesta sin índice verificable' in states['Ambiente']['status']
assert states['Comunidad de Madrid']['outcome']=='error'
assert 'sin índice verificable' in states['Comunidad de Madrid']['status']
assert 'sin descarga válida' not in states['Comunidad de Madrid']['status']
assert 'secret-diagnostic' not in json.dumps(states)
later='2026-12-24T12:00:00+00:00'
_,failed,_=collect_all({'source_states':states,'scan_state':scans,'docs':batch},D,later,rule,
                       lambda u:(_ for _ in ()).throw(OSError('not public')))
assert failed['Ambiente']['outcome']=='error' and failed['Ambiente']['last_success']==NOW
assert '3 páginas sin descarga válida' in failed['Ambiente']['status']
assert 'sin índice verificable' not in failed['Ambiente']['status']
print('ATL-001: download versus invalid index, mixed coverage, preserved timestamps: OK')

# ATL-001: bounded, safe diagnostic records, not in the published feed.
import socket, ssl, urllib.error
log=[]
def diagnosable(u):
 if u==A:raise urllib.error.HTTPError(u+'?secret=DO_NOT_LOG',403,'private response',{},None)
 if u==EXTRA['Ambiente'][0]:raise urllib.error.URLError(TimeoutError('private timeout'))
 if u==EXTRA['Ambiente'][1]:raise urllib.error.URLError(socket.gaierror('private DNS'))
 if u==C:raise urllib.error.URLError(ssl.SSLError('private TLS'))
 raise OSError('private other source')
_,diagnosed,_=collect_all({'source_states':states},D,later,rule,diagnosable,diagnostic=log.append)
assert len(log)==4 and all('host=www.comunidad.madrid' in x and 'checked='+later in x for x in log)
assert {x.split('result=')[1] for x in log}=={'http_403','timeout','dns','tls'}
assert all('private' not in x and 'DO_NOT_LOG' not in x and '?' not in x for x in log)
assert diagnosed['Ambiente']==failed['Ambiente'] and 'http_403' not in json.dumps(diagnosed)
log.clear()
_,_,_=collect_all({},D,NOW,rule,mixed,diagnostic=log.append)
assert len(log)==4 and sorted(x.split('result=')[1] for x in log)==['download_other','index_unverified','index_unverified','verified_index']
print('ATL-001: fixed-class diagnostic, no raw error or URL, only four regional index attempts: OK')

# Scoped municipal list: publication dates on individual cards, no raw titles,
# filenames/navigation alone or external links treated as actual notices.
from areas import classify as real_classify
M=AY+'/tu-ayuntamiento/normativa?tema=193&tipo=All'
def consultation(title,day,path,kind='Consulta Previa',theme='Movilidad'):
 return f'<div class="node node-normativa node-teaser"><div class="field-name-field-tipo-normativa">{kind}</div><div class="field-name-field-tema-normativa">Tema: {theme}</div><div class="field-name-field-fecha-normativa">Publicada: {day}</div><div class="field-name-field-pdf-normativa"><a href="{path}">archivo.pdf</a></div><div class="field-name-title"><a href="{path}">{title}</a></div></div>'
fixture=(''.join([
 consultation('Elaboración de ordenanza de movilidad, tráfico y circulación de Boadilla del Monte','23/12/2026','/sites/default/files/documentos/ordenanzas/trafico.pdf'),
 consultation('Elaboración de ordenanza de estacionamiento regulado de Boadilla del Monte','23/12/2026','/sites/default/files/documentos/ordenanzas/parking.pdf'),
 consultation('Consulta previa a ordenanza de circulación y movilidad de Boadilla del Monte','25/06/2021','/sites/default/files/documentos/ordenanzas/old.pdf'),
 consultation('Ordenanza de movilidad de Boadilla del Monte','21/01/2025','/sites/default/files/documentos/ordenanzas/adopted.pdf','Normativa General'),
 consultation('Ordenanza de movilidad de Boadilla del Monte','23/12/2026','https://evil.example/secret.pdf'),
 consultation('Ordenanza de movilidad de Boadilla del Monte','23/12/2026','/sites/default/files/documentos/ordenanzas/other.pdf',theme='Cultura'),
 consultation('Ordenanza de movilidad de Boadilla del Monte','invalid','/sites/default/files/documentos/ordenanzas/invalid.pdf'),
 ])).encode()
d26=dt.date(2026,12,26)
def mobility_source(u):
 if u==M:return fixture
 raise OSError()
assert M in EXTRA.get('Movilidad municipal',[])
rows,ss,scan=collect_all({},d26,'2026-12-26T17:00:00+00:00',real_classify,mobility_source)
assert len(rows)==3 and len({r['key'] for r in rows})==3
recent=[r for r in rows if r['day']=='2026-12-23']
assert len(recent)==2 and len({r['title'] for r in recent})==2 and all(r['areas']==['Todo el municipio'] and not r['baseline'] and r['title'].startswith('Consulta previa') for r in recent)
assert next(r for r in rows if r['day']=='2021-06-25')['baseline']
assert ss['Movilidad municipal']['outcome']=='partial' and 'consultas previas' in ss['Movilidad municipal']['status']
assert all('evil.example' not in r['url'] and 'invalid.pdf' not in r['url'] for r in rows)
print('Movilidad: dos consultas recientes diferenciadas, publicación, alcance y archivo histórico: OK')
