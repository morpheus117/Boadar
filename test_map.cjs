const {readFileSync}=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=readFileSync('index.html','utf8'),js=html.match(/<script>([\s\S]+)<\/script>/)[1],areas=JSON.parse(readFileSync('areas.json')),geo=JSON.parse(readFileSync('area-geometries.json')),el={};
let externalLoads=0;const mock=id=>el[id]??={value:'',setAttribute(){},get innerHTML(){return this._html||''},set innerHTML(v){this._html=v;if(id==='mapContextMount'&&v.includes('data-street-bounds'))externalLoads++}};
const ctx=vm.createContext({document:{getElementById:mock},URL,Intl,Date,setTimeout,clearTimeout,location:{hostname:'local-preview'},localStorage:{getItem(){},setItem(){}},fetch:async u=>({ok:true,json:async()=>u==='areas.json'?areas:geo})});
const run=q=>vm.runInContext(q,ctx);
const from=value=>JSON.parse(JSON.stringify(value));
const scope=()=>from(run('getMapModel().scope'));
const view=()=>from(run('getMapModel().viewScope'));
const bbox=()=>from(run('getMapModel().fit.bounds'));
const current=()=>from(run('[...selected]'));
const contains=(bounds,lon,lat)=>lon>=bounds[0]&&lon<=bounds[2]&&lat>=bounds[1]&&lat<=bounds[3];
const center=b=>[(b[0]+b[2])/2,(b[1]+b[3])/2];
const hits=(lon,lat,tol=0)=>from(run('mapHitCandidates(getMapModel(),'+lon+','+lat+','+tol+')'));
const click=(lon,lat)=>from(run('mapClickAt('+lon+','+lat+',0)'));
const choose=id=>run("chooseMapArea('"+id+"')");
const delay=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
 await run(js);await run('switchPage(4);loadGeometries()');
 const ids=from(run('Object.keys(geoEntries)'));
 assert.equal(ids.length,Object.keys(geo).length,'Rejected actual source/geometry row');
 assert(ids.includes('MUNICIPIO')&&ids.includes('AH-38')&&ids.includes('AH-26'));assert(ids.every(id=>areas.some(a=>a.id===id)));
 for(let n=1;n<=42;n++)assert(ids.includes('AH-'+String(n).padStart(2,'0')));
 assert.equal(areas.length,68);
 assert(el.catalogStatus.textContent.includes('68 opciones seleccionables'));
 run("$('zoneSearch').value='UE-2';renderZoneList()");
 assert(el.zoneList.innerHTML.includes('SUB-AH26-UE2')&&el.zoneList.innerHTML.includes('area-AH-26'));
 assert(!el.zoneList.innerHTML.includes('area-AH-22')&&!el.zoneList.innerHTML.includes('area-AH-23')&&!el.zoneList.innerHTML.includes('area-AH-24'));
 run("$('zoneSearch').value='';renderZoneList()");
 assert.equal((el.zoneList.innerHTML.match(/type="checkbox"/g)||[]).length,68,'The full catalogue remains visible/searchable in map mode');
 assert(el.zoneList.innerHTML.includes('Vector de referencia')&&el.zoneList.innerHTML.includes('Encuadre aproximado')&&el.zoneList.innerHTML.includes('Sin geometría disponible'));
 assert.equal((el.zoneList.innerHTML.match(/zone-map-status unavailable/g)||[]).length,areas.filter(a=>!Object.hasOwn(geo,a.id)).length);
 assert.deepEqual(scope(),geo.MUNICIPIO.bounds);assert.deepEqual(view(),geo.MUNICIPIO.bounds);
 assert(el.mapMain.innerHTML.includes('data-map-bounds')&&!el.mapContextMount.innerHTML.includes('data-street-bounds'));
 assert(el.mapMain.innerHTML.includes('onclick="mapClick(event)"')&&el.mapMain.innerHTML.includes('keyboardMapArea'));
 const base=bbox();
 // Verify exact shared rectangular footprint and complete coverage, including
 // when the viewport changes. OSM projected tile boundaries match the plan.
 function checkTiles(){
   const tiles=from(run('streetTileLayout(getMapModel().fit)'));
   assert(tiles.length>0&&tiles.length<=30);
   assert(tiles.every(t=>t.x>=0&&t.y>=0&&t.x<2**t.z&&t.y<2**t.z));
   for(let x=0;x<=100;x+=5)for(let y=0;y<=100;y+=5)
     assert(tiles.some(t=>t.left<=x+1e-8&&t.left+t.width>=x-1e-8&&t.top<=y+1e-8&&t.top+t.height>=y-1e-8),'Gap in tile coverage');
   const t=tiles[0],lon=t.x/2**t.z*360-180,lat=Math.atan(Math.sinh(Math.PI*(1-2*t.y/2**t.z)))*180/Math.PI;
   const projected=from(run('getMapModel().fit.project('+lon+','+lat+')'));
   assert(Math.abs(t.left*7.2-projected[0])<1e-8&&Math.abs(t.top*4.7-projected[1])<1e-8);
 }
 checkTiles();
 // Every approximate extent center is a hit, even though its SVG fill is none.
 let nRect=0;
 for(const [id,g] of Object.entries(geo)){
   if(g.geometry||id==='MUNICIPIO')continue;
   const p=center(g.bounds);
   assert(contains(base,...p),'Municipal overview should contain '+id);
   assert(hits(...p).some(x=>x.id===id),'Click center did not find '+id);nRect++;
 }
 assert(nRect===Object.entries(geo).filter(([id,g])=>id!=='MUNICIPIO'&&!g.geometry).length);
 // The real AH26 approximate extent and its actual subarea vector overlap.
 const sub=geo['SUB-AH26-UE2'];assert(sub.geometry);
 let point=center(sub.bounds);
 if(!hits(...point).some(x=>x.id==='SUB-AH26-UE2')){
   const ring=sub.geometry.coordinates[0];
   point=ring.find(p=>hits(...p).some(x=>x.id==='SUB-AH26-UE2'&&hits(...p).some(a=>a.id==='AH-26')));
 }
 assert(point,'No common point of AH26 and child found');
 const overlap=click(...point),childIndex=overlap.findIndex(x=>x.id==='SUB-AH26-UE2'),parentIndex=overlap.findIndex(x=>x.id==='AH-26');
 assert(childIndex>=0&&parentIndex>=0&&childIndex<parentIndex,'Specific subarea should precede its parent');
 assert.equal(current().length,0,'Overlap must not silently pick one');
 assert(el.mapMain.innerHTML.includes('map-choice-SUB-AH26-UE2')&&el.mapMain.innerHTML.includes('map-choice-AH-26'));
 for(const hit of overlap)assert(el.mapMain.innerHTML.includes('map-choice-'+hit.id),'Missing overlap option '+hit.id);
 choose('SUB-AH26-UE2');choose('AH-26');assert(current().includes('SUB-AH26-UE2')&&current().includes('AH-26'));
 assert.deepEqual(bbox(),base,'Free picks must preserve the overview');
 run('clearAreas()');assert.deepEqual(bbox(),base);
 // Distant actual areas can be picked sequentially from the same view.
 function pickByPoint(id){const g=geo[id],p=center(g.bounds),found=click(...p);assert(found.some(x=>x.id===id));if(found.length>1||found[0]?.near)choose(id);assert(current().includes(id));}
 pickByPoint('AH-38');assert.deepEqual(bbox(),base);
 pickByPoint('AH-09');assert.deepEqual(bbox(),base);
 const union=[Math.min(geo['AH-38'].bounds[0],geo['AH-09'].bounds[0]),Math.min(geo['AH-38'].bounds[1],geo['AH-09'].bounds[1]),Math.max(geo['AH-38'].bounds[2],geo['AH-09'].bounds[2]),Math.max(geo['AH-38'].bounds[3],geo['AH-09'].bounds[3])];
 assert.deepEqual(scope(),union);
 run('resetMapZoom()');assert.deepEqual(view(),union);assert.notDeepEqual(bbox(),base);
 run('mapFullView()');assert.deepEqual(bbox(),base);assert.equal(current().length,2);
 // Sidebar auto fit and optional map autozoom are distinct, intentional modes.
 run("clearAreas();toggleArea('AH-38')");assert.deepEqual(view(),geo['AH-38'].bounds);
 run("clearAreas();changeMapAutoZoom(true);keyboardMapArea('AH-26')");assert.deepEqual(view(),geo['AH-26'].bounds);
 run("changeMapAutoZoom(false);clearAreas();keyboardMapArea('AH-38')");assert.deepEqual(bbox(),base);
 run("toggleArea('SIN-AMBITO')");assert(current().includes('SIN-AMBITO'));assert(el.mapMain.innerHTML.includes('Sin geometría disponible')&&el.mapMain.innerHTML.includes('Ámbito no determinado'));
 run('clearAreas()');assert.deepEqual(bbox(),base);
 // Regression: Muse observed overlapping labels for these two zones in the overview.
 run("toggleArea('ZONA-MONTE');toggleArea('ZONA-MILAGROSA');mapFullView()");
 assert(el.mapMain.innerHTML.includes('data-map-label="ZONA-MONTE"'));
 assert(el.mapMain.innerHTML.includes('data-map-label="ZONA-MILAGROSA"'));
 const placements=from(run("[...selected].map(id=>{const b=geoEntries[id].bounds,f=getMapModel().fit.project;const p=f((b[0]+b[2])/2,(b[1]+b[3])/2);return {id,text:mapLabel(id),chosen:true,mx:p[0],my:p[1],area:1}}).filter(x=>x.id!=='MUNICIPIO')"));
 const collision=from(run('placeMapLabels('+JSON.stringify(placements)+')'));
 assert.equal(collision.length,2,'Both forest labels should fit in the overview');
 const [a,b]=collision.map(x=>x.box);
 assert(a[2]<=b[0]||a[0]>=b[2]||a[3]<=b[1]||a[1]>=b[3],'Conservative text boxes must not overlap');
 assert(el.mapMain.innerHTML.includes('class="map-scope-list"')&&el.mapMain.innerHTML.includes('<dt>Monte de Boadilla</dt>')&&el.mapMain.innerHTML.includes('<dt>La Milagrosa</dt>'));
 assert(el.mapMain.innerHTML.includes('Alcance de los ámbitos seleccionados</summary><dl'));
 // Clicking the link beneath an open mobile filter closes the filter, keeps
 // the selection, focuses and scrolls the stable view heading.
 run("matchMedia=()=>({matches:true});requestAnimationFrame=fn=>fn();$('areaDetails').open=true;$('viewTitle').focus=()=>{$('viewTitle').focused=true};$('viewTitle').scrollIntoView=o=>{$('viewTitle').scroll=o};showMapFromFilter()");
 assert.equal(run('page'),4);assert.equal(el.areaDetails.open,false);assert.equal(el.viewTitle.focused,true);assert.equal(el.viewTitle.scroll.block,'start');
 assert(current().includes('ZONA-MONTE')&&current().includes('ZONA-MILAGROSA'));
 run("matchMedia=()=>({matches:false});$('areaDetails').open=true;showMapFromFilter()");
 assert.equal(el.areaDetails.open,true,'Desktop filter should stay visible');
 run('clearAreas()');assert.deepEqual(bbox(),base);
 // Geometry with holes and true multipolygons: no bounding-box-only false positives.
 assert(run("pointInGeometry(1,1,{coordinates:[[[[0,0],[4,0],[4,4],[0,4],[0,0]],[[.5,.5],[1.5,.5],[1.5,1.5],[.5,1.5],[.5,.5]]]]})")===false);
 assert(run("pointInGeometry(2,2,{coordinates:[[[[0,0],[4,0],[4,4],[0,4],[0,0]],[[.5,.5],[1.5,.5],[1.5,1.5],[.5,1.5],[.5,.5]]]]})")===true);
 assert(run("pointInGeometry(6,6,{coordinates:[[[[0,0],[2,0],[2,2],[0,2],[0,0]]],[[[5,5],[7,5],[7,7],[5,7],[5,5]]]]})")===true);
 assert(run("pointInGeometry(4,4,{coordinates:[[[[0,0],[2,0],[2,2],[0,2],[0,0]]],[[[5,5],[7,5],[7,7],[5,7],[5,5]]]]})")===false);
 // Responsive screen transformation fallback test: 360 x 235 exactly one-half viewBox.
 const p=from(run('mapScreenPoint({getBoundingClientRect(){return {left:20,top:10,width:360,height:235}}},{clientX:200,clientY:127.5})'));
 assert.equal(p.x,360);assert.equal(p.y,235);assert(p.tolerance<=12);
 const projected=from(run('getMapModel().fit.project(-3.92,40.42)'));
 const roundtrip=from(run('getMapModel().fit.unproject('+projected[0]+','+projected[1]+')'));
 assert(Math.abs(roundtrip[0]+3.92)<1e-10&&Math.abs(roundtrip[1]-40.42)<1e-10);
 // OSM context remains local-only by default; opt-in updates only if the
 // actual viewport changes, and debounces multiple zoom operations.
 assert.equal(externalLoads,0);
 run('mapContext()');assert.equal(externalLoads,1);assert(el.mapContextMount.innerHTML.includes('tile.openstreetmap.org')&&!el.mapContextMount.innerHTML.includes('<iframe'));checkTiles();
 pickByPoint('AH-38');pickByPoint('AH-09');assert.deepEqual(bbox(),base);assert.equal(externalLoads,1);
 run('resetMapZoom();setMapZoom(1);setMapZoom(-1)');await delay(600);assert.equal(externalLoads,2);
 assert(el.mapContextMount.innerHTML.includes(bbox().map(n=>n.toFixed(6)).join(',')));checkTiles();
 run('clearAreas();toggleArea(\'AH-38\')');await delay(600);checkTiles();assert(el.mapContextMount.innerHTML.includes(bbox().map(n=>n.toFixed(6)).join(',')));
 run('clearAreas()');await delay(600);checkTiles();assert(el.mapContextMount.innerHTML.includes(base.map(n=>n.toFixed(6)).join(',')));
 run('mapContext()');assert(!el.mapContextMount.innerHTML.includes('data-street-bounds'));
 run('clearAreas()');assert.equal(externalLoads,4);assert.deepEqual(bbox(),base);
 console.log('Real map valid: '+ids.length+' map extents, '+ids.filter(id=>geo[id].geometry).length+' polygons; '+nRect+' rectangle centers, actual AH26 overlap, distant picks, auto-fit, keyboard/list, 68 catalog rows, holes, responsive transform, opt-in/debounced context: OK');
})().catch(err=>{console.error(err);process.exitCode=1;});
