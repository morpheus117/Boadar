import datetime as dt,json
from refresh import update
d=dt.date(2026,12,22)
item={'identificador':'BOE-B-2026-123','titulo':'Boadilla del Monte · Evaluación ambiental en Valenoso','url_pdf':{'texto':'https://www.boe.es/a/BOE-B-2026-123.pdf'}}
bad={**item,'identificador':'BOE-B-2026-124','url_pdf':{'texto':'https://fake.example/BOE-B-2026-124.pdf'}}
unrelated={**item,'identificador':'BOE-B-2026-125','titulo':'Boadilla del Monte · nombramiento','url_pdf':{'texto':'https://www.boe.es/a/BOE-B-2026-125.pdf'}}
def response(day):
 return json.dumps({'status':{'code':200},'data':{'sumario':{'metadatos':{'fecha_publicacion':'20261222'},'diario':[{'item':[item,bad,unrelated]}]}}}).encode()
x=update({},d,response)
assert len(x['docs'])==1 and x['partial']
assert update(x,d,response)['docs']==x['docs']
y=update(x,d+dt.timedelta(days=1),response)
assert y['docs']==x['docs'] and 'No se pudo' in y['status']
print('source allowlist, deduplication, historical persistence, date check and failure status: OK')
from refresh import parse_bocm
feed=b'<rss><channel><item><link>https://www.bocm.es/bocm-20261222-7</link><description>Boadilla del Monte: estudio ambiental de Valenoso. Nombre privado: XXX.</description></item></channel></rss>'
b=parse_bocm(feed,d)
assert b[0]['key']=='BOCM-20261222-7' and 'XXX' not in str(b)
assert update({},d,response,lambda:feed)['statuses']['BOCM'].startswith('RSS oficial consultado')
print('BOCM date, source, classification and data minimization: OK')

# A previously unobserved BOE issue arrives late. Today's issue is valid
# but has no matching title; yesterday's document must appear detected today.
def make_response(target,items):
 return json.dumps({'status':{'code':200},'data':{'sumario':{'metadatos':{'fecha_publicacion':target.strftime('%Y%m%d')},'diario':[{'item':items}]}}}).encode()
yesterday=d-dt.timedelta(days=1)
fixed=dt.datetime(2026,12,22,10,0,tzinfo=dt.timezone.utc)
def late_response(target):
 return make_response(target,[item] if target==yesterday else [])
late=update({},d,late_response,lambda:feed,now=fixed)
late_item=next(r for r in late['docs'] if r['key']==item['identificador'])
assert late_item['day']==yesterday.isoformat()
assert late_item['detected']==d.isoformat() and late_item['revision']==1
assert late['source_states']['BOE']['last_issue']==d.isoformat()
assert len(late['edition'])==12

# A curated metadata change gets a new immutable history version, not a
# repeated notification for an identical capture, irrespective of old order.
rev_item={**item,'titulo':'Boadilla del Monte · urbanismo y vivienda en Valenoso'}
base=update({},d,response,lambda:feed,now=fixed)
changed_response=lambda target:make_response(target,[rev_item] if target==d else [])
later=fixed+dt.timedelta(hours=1)
revised=update(base,d,changed_response,lambda:feed,now=later)
assert sorted(r['revision'] for r in revised['docs'] if r['key']==item['identificador'])==[1,2]
for order in [revised['docs'],list(reversed(revised['docs']))]:
 shuffled={**revised,'docs':order}
 repeated=update(shuffled,d,changed_response,lambda:feed,now=later)
 assert repeated['docs']==revised['docs'], 'Unchanged data creates a duplicate or depends on history order'

# Both sources fail, preserving both versions and the last confirmed times.
def down(*args): raise OSError('fixture')
failed=update(revised,d+dt.timedelta(days=1),down,down,now=later+dt.timedelta(days=1))
assert failed['docs']==revised['docs']
for name in ['BOE','BOCM']:
 assert failed['source_states'][name]['outcome']=='error'
 assert failed['source_states'][name]['last_success']==revised['source_states'][name]['last_success']
 assert failed['source_states'][name]['last_issue']==d.isoformat()
 assert failed['source_states'][name]['checked_at']!=failed['source_states'][name]['last_success']

# Yesterday's BOCM feed can be read without falsely marking today verified.
bocm_late=update({},d+dt.timedelta(days=1),down,lambda:feed,now=later+dt.timedelta(days=1))
assert bocm_late['source_states']['BOCM']['outcome']=='error'
assert bocm_late['source_states']['BOCM']['last_issue']==d.isoformat()
assert bocm_late['docs'][0]['detected']=='2026-12-23' and bocm_late['docs'][0]['day']=='2026-12-22'

# Official exclusions apply only to ordinary publications. No false failure
# or false confirmation of an extraordinary issue.
for date in [dt.date(2026,12,25),dt.date(2026,12,27),dt.date(2027,1,1),dt.date(2027,3,26),dt.date(2026,4,3)]:
 checked=update(base,date,down,lambda: (_ for _ in ()).throw(AssertionError('unexpected fetch on no regular issue')),now=fixed)
 assert checked['source_states']['BOCM']['outcome']=='no_regular_issue'
 assert checked['source_states']['BOCM']['last_success']==base['source_states']['BOCM']['last_success']
 assert 'extraordinarios no comprobados' in checked['source_states']['BOCM']['status']
assert not __import__('refresh').bocm_no_regular_issue(dt.date(2026,12,26))
print('Late BOE/BOCM discovery, version history, failure freshness, edition ID and calendar fixtures: OK')

# Web collectors supply nullable publication dates, are baselined on first
# parse, and material normalized metadata changes create a new revision.
web={'key':'WEB-'+'a'*20,'title':'Urbanismo y vivienda · Valenoso','source':'EMSV',
     'url':'https://emsv.es/Vivienda/intenCurso/108viviendas.html','day':None,
     'areas':['Valenoso'],'topic':'Urbanismo y vivienda','content_hash':'b'*64,'baseline':True}
web_urls={'EMSV':'https://emsv.es/'}
state=lambda now:{'EMSV':{'status':'Índice consultado','outcome':'ok','checked_at':now,'last_success':now,'last_issue':None}}
def web_collect(prev,target,now,classify,request=None):
 return [web],state(now),{'EMSV':{'baseline':True}}
integrated=update({},d,response,lambda:feed,now=fixed,collector=web_collect,source_urls=web_urls)
w=next(r for r in integrated['docs'] if r['key']==web['key'])
assert w['detected'] is None and w['day'] is None and w['revision']==1 and w['baseline']
assert integrated['source_urls']['EMSV']=='https://emsv.es/' and integrated['scan_state']['EMSV']['baseline']
assert integrated['partial'] and integrated['coverage_version']==3
unchanged=update(integrated,d,response,lambda:feed,now=later,collector=web_collect,source_urls=web_urls)
assert unchanged['docs']==integrated['docs']
def web_change(prev,target,now,classify,request=None):
 return [{**web,'content_hash':'c'*64,'baseline':False}],state(now),prev['scan_state']
updated=update(integrated,d,response,lambda:feed,now=later,collector=web_change,source_urls=web_urls)
assert len([r for r in updated['docs'] if r['key']==web['key']])==2
w=next(r for r in updated['docs'] if r['key']==web['key'])
assert w['detected']==d.isoformat() and w['revision']==2 and not w['baseline']
assert all(r['source'] in {'BOE','BOCM','EMSV'} for r in updated['docs'])
oldfeed={'boe_verified_days':[yesterday.isoformat()],'docs':[]}
expanded=update(oldfeed,d,late_response,lambda:feed,now=fixed)
w=next(r for r in expanded['docs'] if r['key']==item['identificador'])
assert w['day']==yesterday.isoformat() and w['detected'] is None and w['baseline']
print('Web baseline, nullable date, material revisions, source states, expanded scope migration: OK')
# v2 issue verification is insufficient after expanding geographic scope.
failed_expansion=update(oldfeed,d,down,down,now=fixed)
assert failed_expansion['boe_verified_days']==[]
assert failed_expansion['coverage_version']==3
recovered=update(failed_expansion,d+dt.timedelta(days=1),lambda day:make_response(day,[item] if day==d else []),down,now=later+dt.timedelta(days=1))
assert any(r['day']==d.isoformat() for r in recovered['docs'])
print('Expanded-scope retry after failed migration: OK')
def failed_collector(*args,**kwargs): raise OSError('fixture')
coordinator_failed=update(integrated,d,down,down,now=later,collector=failed_collector,source_urls=web_urls)
assert coordinator_failed['docs']==integrated['docs'] and coordinator_failed['scan_state']==integrated['scan_state']
assert coordinator_failed['source_states']['EMSV']['outcome']=='error'
assert coordinator_failed['source_states']['EMSV']['last_success']==integrated['source_states']['EMSV']['last_success']
print('Collector coordinator failure retains history and honest per-source state: OK')
