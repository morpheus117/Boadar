const {readFileSync}=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const s=readFileSync('index.html','utf8').match(/<script>([\s\S]+)<\/script>/)[1];
const els={};
const mock=(id)=>els[id]??={style:{},value:''};
const current=new Date('2026-12-22T13:00:00Z');
class FixedDate extends Date{constructor(...a){super(...(a.length?a:[current]))} static now(){return +current}}
const prior={key:'BOE-B-2026-123',title:'Urbanismo y vivienda · Valenoso',url:'https://www.boe.es/a/BOE-B-2026-123.pdf',areas:['Valenoso'],day:'2026-12-21',detected:'2026-12-21',detected_at:'2026-12-21T11:00:00Z',revision:1};
const latest={...prior,title:'Ambiente y arbolado · Valenoso',detected:'2026-12-22',detected_at:'2026-12-22T11:00:00Z',revision:2};
const data={day:'2026-12-22',checked:'2026-12-22T11:00:00Z',edition:'abcdef012345',status:'Sumario oficial consultado',partial:true,
 statuses:{BOE:'Sumario oficial consultado',BOCM:'No se pudo verificar'},
 source_states:{BOE:{outcome:'ok',checked_at:'2026-12-22T11:00:00Z',last_issue:'2026-12-22',last_success:'2026-12-22T11:00:00Z'},BOCM:{outcome:'error',checked_at:'2026-12-22T11:00:00Z',last_issue:'2026-12-21',last_success:'2026-12-21T11:00:00Z'}},
 docs:[latest,prior]};
let fail=false;
const cache=new Map;
const ctx=vm.createContext({document:{getElementById:mock},location:{hostname:'morpheus117.github.io'},fetch:async(url)=>{assert.equal(url,'https://raw.githubusercontent.com/morpheus117/Boadar/main/radar-feed.json');if(fail)throw Error('offline');return {ok:true,json:async()=>data}},Intl,Date:FixedDate,localStorage:{getItem:k=>cache.get(k),setItem:(k,v)=>cache.set(k,v)}});
(async()=>{
 await vm.runInContext(s,ctx);
 assert(mock('out').innerHTML.includes(latest.title),'No renderizó el documento de ayer detectado hoy');
 assert(!mock('out').innerHTML.includes(prior.title),'Renderizó la versión antigua');
 assert(mock('out').innerHTML.includes('Publicado: 2026-12-21 · Detectado: 2026-12-22'));
 assert(mock('out').innerHTML.includes('108 viviendas protegidas en venta'),'Falta el fixture manual de EMSV');
 assert(mock('msg').textContent.includes('Cobertura parcial'));
 assert(mock('msg').textContent.includes('abcdef012345'));
 assert(mock('stats').innerHTML.includes('1 / 2'));
 data.docs.reverse();
 await vm.runInContext('dailyFeed()',ctx);
 assert(mock('out').innerHTML.includes(latest.title)&&!mock('out').innerHTML.includes(prior.title),'La selección depende del orden de entrada');
 vm.runInContext('page=2;draw()',ctx);
 assert(mock('out').innerHTML.includes(latest.title)&&mock('out').innerHTML.includes(prior.title),'No conserva ambas versiones');
 vm.runInContext('page=3;draw()',ctx);
 assert(mock('out').innerHTML.includes('Última consulta correcta'));
 assert(mock('out').innerHTML.includes('Último número comprobado: 2026-12-21'));
 assert(mock('out').innerHTML.includes('No forma parte de la comprobación automática'));
 fail=true;
 vm.runInContext('page=0;draw()',ctx);
 await vm.runInContext('dailyFeed()',ctx);
 assert(mock('msg').textContent.includes('última edición válida'));
 assert(mock('out').innerHTML.includes(latest.title),'No conservó edición válida');
 console.log('HTML entry point: late discovery, latest version in both orders, history, source freshness, edition, EMSV fixture and cached fallback: OK');
})().catch(err=>{console.error(err);process.exitCode=1;});
