const {readFileSync}=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const s=readFileSync('index.html','utf8').match(/<script>([\s\S]+)<\/script>/)[1];
const els={};
const mock=(id)=>els[id]??={style:{},value:'',setAttribute(k,v){this[k]=v}};
const current=new Date('2026-12-22T13:00:00Z');
class FixedDate extends Date{constructor(...a){super(...(a.length?a:[current]))} static now(){return +current}}
const prior={key:'BOE-B-2026-123',title:'Urbanismo y vivienda · Valenoso',url:'https://www.boe.es/a/BOE-B-2026-123.pdf',areas:['Valenoso'],day:'2026-12-21',detected:'2026-12-21',detected_at:'2026-12-21T11:00:00Z',revision:1,source:'BOE'};
const latest={...prior,title:'Ambiente y arbolado · Valenoso',detected:'2026-12-22',detected_at:'2026-12-22T11:00:00Z',revision:2};
const olivar={key:'WEB-12345678901234567890',title:'Movilidad · El Olivar III',url:'https://ayuntamientoboadilladelmonte.org/noticia',areas:['AH-26'],day:null,detected:'2026-12-22',source:'Noticias municipales',content_hash:'p'};
const other={key:'WEB-11145678901234567890',title:'Urbanización · Las Lomas',url:'https://ayuntamientoboadilladelmonte.org/acta',areas:['Las Lomas'],day:'2026-12-22',detected:'2026-12-22',source:'Urbanismo'};
const multi={...other,key:'WEB-22245678901234567890',title:'Conexión entre tres áreas',areas:['Las Lomas','Valenoso','AH-26']};
const baseline={...other,key:'WEB-33345678901234567890',title:'Referencia de partida',detected:'2026-12-22',baseline:true};
const duplicate={...baseline,key:'WEB-99945678901234567890',url:'https://www.emsv.es/Vivienda/intenCurso/108viviendas.html',source:'EMSV',title:'Referencia duplicada de promoción'};
const municipality={...other,key:'WEB-44445678901234567890',title:'Actuación municipal general',areas:['Todo el municipio']};
const unknown={...other,key:'WEB-55545678901234567890',title:'Ubicación sin precisar',areas:['Ámbito no determinado']};
const areaData=JSON.parse(readFileSync('areas.json','utf8'));
assert(areaData.length>=68&&areaData.filter(x=>/^AH-\d{2}$/.test(x.id)).length===42);
const data={day:'2026-12-22',checked:'2026-12-22T11:00:00Z',edition:'abcdef012345',status:'Sumario oficial consultado',partial:true,
 statuses:{BOE:'Sumario oficial consultado',BOCM:'No se pudo verificar','Noticias municipales':'Consulta correcta','Urbanismo':'Consulta parcial'},
 source_urls:{BOE:'https://www.boe.es/diario_boe/',BOCM:'https://www.bocm.es/','Noticias municipales':'https://ayuntamientoboadilladelmonte.org/noticias','Urbanismo':'https://ayuntamientoboadilladelmonte.org/urbanismo'},
 source_states:{BOE:{outcome:'ok',checked_at:'2026-12-22T11:00:00Z',last_issue:'2026-12-22',last_success:'2026-12-22T11:00:00Z'},BOCM:{outcome:'error',checked_at:'2026-12-22T11:00:00Z',last_issue:'2026-12-21',last_success:'2026-12-21T11:00:00Z'},'Noticias municipales':{outcome:'ok',checked_at:'2026-12-22T11:00:00Z',last_issue:null,last_success:'2026-12-22T11:00:00Z'},Urbanismo:{outcome:'partial',checked_at:'2026-12-22T11:00:00Z',last_success:'2026-12-22T11:00:00Z'}},
 docs:[latest,prior,olivar,other,multi,baseline,duplicate,municipality,unknown]};
// Synthetic geometry fixture: deliberately not published as geographical truth.
// Actual geography import/coverage has a separate validation test.
const geometrySource='https://ayuntamientoboadilladelmonte.org/planeamiento';
function polygon(bounds){const [w,s,e,n]=bounds;return {type:'Polygon',coordinates:[[[w,s],[e,s],[e,n],[w,n],[w,s]]]}}
const boundsMun=[-3.98,40.377,-3.83,40.46],boundsVal=[-3.94,40.405,-3.92,40.42],boundsOliv=[-3.96,40.417,-3.949,40.43];
const mapData={
 MUNICIPIO:{bounds:boundsMun,geometry:polygon(boundsMun),source:geometrySource,precision:'Contorno municipal de referencia (fixture)'},
 'AH-38':{bounds:boundsVal,geometry:polygon(boundsVal),source:geometrySource,precision:'Polígono (fixture)'},
 'AH-26':{bounds:boundsOliv,geometry:polygon(boundsOliv),source:geometrySource,precision:'Polígono (fixture)'},
 'AH-11':{bounds:[-3.91,40.43,-3.90,40.435],source:geometrySource,precision:'Extensión (fixture)'},
 'AH-15':{bounds:boundsVal,geometry:polygon(boundsVal),source:'https://ayuntamientoboadilladelmonte.org.evil.test/planeamiento',precision:'Inválido'}
};
let fail=false;
const cache=new Map;
const ctx=vm.createContext({document:{getElementById:mock},location:{hostname:'morpheus117.github.io'},fetch:async(url)=>{if(url==='areas.json')return {ok:true,json:async()=>areaData};if(url==='area-geometries.json')return {ok:true,json:async()=>mapData};assert.equal(url,'https://raw.githubusercontent.com/morpheus117/Boadar/main/radar-feed.json');if(fail)throw Error('offline');return {ok:true,json:async()=>data}},Intl,Date:FixedDate,URL,localStorage:{getItem:k=>cache.get(k),setItem:(k,v)=>cache.set(k,v)}});
const html=()=>vm.runInContext('page===4',ctx)?(mock('mapMain').innerHTML||'')+(mock('mapContextMount').innerHTML||''):mock('out').innerHTML;
(async()=>{
 await vm.runInContext(s,ctx);
 assert(html().includes(latest.title),'No renderizó el documento de ayer detectado hoy');
 assert(!html().includes(prior.title),'Renderizó la versión antigua');
 assert(html().includes('Publicado: 2026-12-21')&&html().includes('Detectado: 2026-12-22'));
 assert(html().includes('108 viviendas protegidas en venta'),'Falta el fixture manual de EMSV');
 assert(!html().includes(baseline.title),'Mostró referencia de partida como novedad');
 assert(html().includes(olivar.title)&&html().includes(other.title),'El estado inicial sin selección debe ser todos');
 assert(html().includes(municipality.title)&&html().includes(unknown.title));
 assert(mock('msg').textContent.includes('abcdef012345'));
 assert(mock('stats').innerHTML.includes('3 / 4'));
 vm.runInContext("toggleArea('AH-38');toggleArea('AH-26')",ctx);
 assert(html().includes(latest.title)&&html().includes(olivar.title)&&html().includes(multi.title));
 assert(!html().includes(other.title)&&!html().includes(municipality.title)&&!html().includes(unknown.title),'OR por dos zonas sin incluir documentos no relacionados');
 assert.equal(mock('areaCount').textContent,'2 ámbitos');
 assert(vm.runInContext("matchesArea({areas:['SUB-AH26-UE2']})",ctx),'Subámbito hijo debe ser relevante al seleccionar el ámbito padre');
 assert(mock('zoneList').innerHTML.includes('La Cárcava')&&mock('zoneList').innerHTML.includes('Centro comercial Las Eras'));
 assert.equal(JSON.stringify(JSON.parse(cache.get('boadar-selected-areas-v3'))),JSON.stringify(['AH-38','AH-26']));
 vm.runInContext("clearAreas()",ctx);assert(html().includes(other.title)&&html().includes(municipality.title));
 vm.runInContext("toggleArea('AH-11')",ctx);assert(html().includes(other.title)&&html().includes(multi.title)&&!html().includes(latest.title));
 vm.runInContext("clearAreas();switchPage(1)",ctx);assert(html().includes(baseline.title),'No incluyó referencia de partida en documentos');
 assert(!html().includes(duplicate.title),'Mostró referencia automática duplicada de la ficha manual');
 vm.runInContext('switchPage(2)',ctx);assert(html().includes(duplicate.title),'Se perdió una versión histórica');
 data.docs.reverse();await vm.runInContext('dailyFeed()',ctx);vm.runInContext('switchPage(0)',ctx);
 assert(html().includes(latest.title)&&!html().includes(prior.title),'La selección depende del orden de entrada');
 vm.runInContext('switchPage(2)',ctx);assert(html().includes(latest.title)&&html().includes(prior.title),'No conserva ambas versiones');
 vm.runInContext('switchPage(3)',ctx);
 assert(html().includes('Última consulta correcta o parcial'));
 assert(html().includes('2026-12-21')&&html().includes('Consulta manual')&&html().includes('Consulta parcial'));
 assert(html().includes('Fuentes automáticas (4)')&&html().includes('Referencias documentales ('));
 assert(html().includes('Referencia documental')&&html().includes('acta_pleno_2018-12-21.pdf'));
 // Latest EMSV collector failure must not erase manual promotion evidence or imply a successful fresh fetch.
 data.statuses.EMSV='No se pudo verificar estructura/lectura de la fuente';
 data.source_urls.EMSV='https://www.emsv.es/Vivienda/enCurso.html';
 data.source_states.EMSV={outcome:'error',checked_at:'2026-12-22T11:00:00Z',last_success:'2026-12-22T10:00:00Z'};
 await vm.runInContext('dailyFeed()',ctx);
 assert(html().includes('Fuentes automáticas (5)'));
 const emsvCard=html().match(/<article class="card"><div class="meta"><h3>EMSV<\/h3>[\s\S]*?<\/article>/)?.[0];
 assert(emsvCard&&emsvCard.includes('No verificada')&&emsvCard.includes('Última consulta correcta o parcial')&&emsvCard.includes('11:00'));
 assert(emsvCard.includes('Consulta manual de la página de promoción')&&emsvCard.includes('108viviendas.html'));
 assert(mock('msg').textContent.includes('2 no verificadas en la última comprobación'));
 const backup={statuses:{...data.statuses},source_urls:{...data.source_urls},source_states:{...data.source_states}};
 const officialNames=['BOE','BOCM','Tablón','Urbanismo','Plenos','Junta','Presupuestos','Noticias municipales','Transparencia','Movilidad municipal','EMSV','Ambiente','Comunidad de Madrid','PLACSP','Madrid (contratación)','Sumarios BOCM'];
 for(const name of officialNames){
  if(!Object.hasOwn(data.statuses,name))data.statuses[name]='Consulta parcial';
  if(!Object.hasOwn(data.source_urls,name))data.source_urls[name]='https://www.bocm.es/';
  if(!Object.hasOwn(data.source_states,name))data.source_states[name]={outcome:'partial',checked_at:'2026-12-22T11:00:00Z',last_success:'2026-12-22T11:00:00Z'};
 }
 await vm.runInContext('dailyFeed()',ctx);
 assert(html().includes('Fuentes automáticas (16)')&&html().includes('Referencias documentales (1)'));
 assert.equal((html().match(/<article class="card">/g)||[]).length,17);
 assert.equal((html().match(/<span class="badge normal">Referencia documental<\/span>/g)||[]).length,1);
 data.statuses=backup.statuses;data.source_urls=backup.source_urls;data.source_states=backup.source_states;
 delete data.statuses.EMSV;delete data.source_urls.EMSV;delete data.source_states.EMSV;
 await vm.runInContext('dailyFeed()',ctx);
 fail=true;vm.runInContext('switchPage(0)',ctx);await vm.runInContext('dailyFeed()',ctx);
 assert(mock('msg').textContent.includes('última edición válida'));
 assert(html().includes(latest.title),'No conservó edición válida');
 assert.throws(()=>vm.runInContext("feedDocs({status:'x',partial:true,day:'2026-12-22',checked:'2026-12-22T11:00:00Z',docs:[{key:'WEB-12345678901234567890',title:'x',url:'https://boe.es.example.com/x',areas:['Valenoso'],day:null}]})",ctx),/document schema/);
 // The Map keeps the selector visible, and selection union zooms the actual extent.
 assert(readFileSync('index.html','utf8').includes('<title>BoaRadar · Radar de Boadilla</title>'));
 assert(readFileSync('index.html','utf8').includes('Palacio del Infante Don Luis'));
 vm.runInContext('clearAreas();switchPage(4)',ctx);
 await vm.runInContext('loadGeometries()',ctx);
 assert.equal(mock('filters').hidden,false,'El filtro debe seguir visible en mapa');
 assert(html().includes('data-area="MUNICIPIO"')&&html().includes('data-area="AH-38"'));
 assert(!html().includes('data-area="AH-15"'),'Dibujó geometría de host no autorizado');
 assert(!html().includes('data-street-bounds'),'No debe solicitar calles de terceros automáticamente');
 const scope=()=>Array.from(vm.runInContext('getMapModel().scope',ctx));
 const span=()=>vm.runInContext('getMapModel().fit.bounds[2]-getMapModel().fit.bounds[0]',ctx);
 assert.deepEqual(scope(),boundsMun);
 const fullSpan=span();
 vm.runInContext("toggleArea('AH-38')",ctx);
 assert.deepEqual(scope(),boundsVal);const oneSpan=span();assert(oneSpan<fullSpan);
 assert(html().includes('Valenoso')&&html().includes('1 ámbito seleccionado'));
 assert(html().includes('data-area="AH-38"')&&html().includes('fill="#d99263"'));
 vm.runInContext("toggleArea('AH-26')",ctx);
 const merged=[Math.min(boundsVal[0],boundsOliv[0]),Math.min(boundsVal[1],boundsOliv[1]),Math.max(boundsVal[2],boundsOliv[2]),Math.max(boundsVal[3],boundsOliv[3])];
 assert.deepEqual(scope(),merged);assert(span()>oneSpan&&span()<fullSpan);
 assert(html().includes('Valenoso')&&html().includes('El Olivar de Mirabal, 3.ª fase'));
 const twoSpan=span();vm.runInContext('setMapZoom(1)',ctx);assert(span()<twoSpan);
 vm.runInContext('resetMapZoom()',ctx);assert.equal(span(),twoSpan);
 vm.runInContext("toggleArea('SIN-AMBITO')",ctx);assert.deepEqual(scope(),merged);assert(html().includes('Sin geometría disponible')&&html().includes('Ámbito no determinado'));
 vm.runInContext("clearAreas();toggleArea('AH-15')",ctx);assert.deepEqual(scope(),boundsMun);assert(html().includes('No se ha inventado un área'));
 vm.runInContext("clearAreas();toggleArea('AH-11')",ctx);assert(html().includes('data-area="AH-11"')&&html().includes('stroke-dasharray="6 4"'),'Sólo extensión: no polígono inventado');
 vm.runInContext('mapContext()',ctx);assert(html().includes('data-street-bounds')&&html().includes('OpenStreetMap</a> contributors'));
 vm.runInContext('clearAreas()',ctx);assert.deepEqual(scope(),boundsMun);assert.equal(span(),fullSpan);assert(html().includes('data-street-bounds'),'Mantener calles activadas debe sincronizar vistas');vm.runInContext('mapContext()',ctx);assert(!html().includes('data-street-bounds'),'Desactivar calles elimina teselas');
 // Map click/keyboard preserves the view unless the optional map autozoom is enabled.
 vm.runInContext('clearAreas();changeMapAutoZoom(false)',ctx);
 vm.runInContext("mapClickAt(-3.93,40.410)",ctx);assert(vm.runInContext("selected.has('AH-38')",ctx));assert.equal(span(),fullSpan);
 vm.runInContext("keyboardMapArea('AH-26')",ctx);assert(vm.runInContext("selected.has('AH-26')",ctx));assert.equal(span(),fullSpan);
 vm.runInContext('resetMapZoom()',ctx);assert.equal(span(),twoSpan);
 vm.runInContext('clearAreas();changeMapAutoZoom(true);mapClickAt(-3.93,40.410)',ctx);assert.equal(span(),oneSpan);
 vm.runInContext('clearAreas();changeMapAutoZoom(false);mapClickAt(-3.905,40.4325)',ctx);assert(vm.runInContext("selected.has('AH-11')",ctx),'Clickable center of fill-none extent');
 vm.runInContext('clearAreas()',ctx);
 console.log('Map: actual-view hold/autozoom, keyboard, full extent hit, union, unknown, context opt-in and synchronized view, brand and illustration: OK');
 console.log('HTML: all scopes, two-area OR + persistence, neutral baseline, stable history, source freshness and cached fallback, trusted URLs: OK');
})().catch(err=>{console.error(err);process.exitCode=1;});
