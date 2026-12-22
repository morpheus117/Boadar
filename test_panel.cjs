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
let fail=false;
const cache=new Map;
const ctx=vm.createContext({document:{getElementById:mock},location:{hostname:'morpheus117.github.io'},fetch:async(url)=>{if(url==='areas.json')return {ok:true,json:async()=>areaData};assert.equal(url,'https://raw.githubusercontent.com/morpheus117/Boadar/main/radar-feed.json');if(fail)throw Error('offline');return {ok:true,json:async()=>data}},Intl,Date:FixedDate,URL,localStorage:{getItem:k=>cache.get(k),setItem:(k,v)=>cache.set(k,v)}});
const html=()=>mock('out').innerHTML;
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
 assert(html().includes('Última consulta correcta'));
 assert(html().includes('2026-12-21')&&html().includes('Consulta manual')&&html().includes('Consulta parcial'));
 fail=true;vm.runInContext('switchPage(0)',ctx);await vm.runInContext('dailyFeed()',ctx);
 assert(mock('msg').textContent.includes('última edición válida'));
 assert(html().includes(latest.title),'No conservó edición válida');
 assert.throws(()=>vm.runInContext("feedDocs({status:'x',partial:true,day:'2026-12-22',checked:'2026-12-22T11:00:00Z',docs:[{key:'WEB-12345678901234567890',title:'x',url:'https://boe.es.example.com/x',areas:['Valenoso'],day:null}]})",ctx),/document schema/);
 console.log('HTML: all scopes, two-area OR + persistence, neutral baseline, stable history, source freshness and cached fallback, trusted URLs: OK');
})().catch(err=>{console.error(err);process.exitCode=1;});
