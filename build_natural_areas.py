import json,math,urllib.request,urllib.parse,concurrent.futures
from pathlib import Path
from osgeo import ogr,osr
P=Path(__file__).parent
L={'m':('UnidadesAdministrativas','IDEM_CM_UNID_ADMIN'),'b':('Zonas','IDEM_MA_MONTES_UP'),'g':('LugaresProtegidos','IDEM_MA_PR_GUADARRAMA'),'r':('Zonas','IDEM_MA_MONTES_PRESERVADOS')}
U={k:'https://idem.comunidad.madrid/geoidem/'+h+'/wfs?'+urllib.parse.urlencode(dict(service='WFS',version='1.0.0',request='GetFeature',typeName=h+':'+l,outputFormat='application/json',srsName='EPSG:25830',bbox='419000,4470000,429100,4479000,EPSG:25830')) for k,(h,l) in L.items()}
def load(k):
 with urllib.request.urlopen(U[k],timeout=30) as r:b=r.read(15_000_001)
 assert len(b)<=15_000_000; j=json.loads(b);assert j['crs']['properties']['name'].endswith('25830');return k,j['features']
with concurrent.futures.ThreadPoolExecutor(4) as pool:F=dict(pool.map(load,L))
def geom(f):
 g=ogr.CreateGeometryFromJson(json.dumps(f['geometry']));return g if g.IsValid() else g.MakeValid()
def union(gs):
 g=gs[0].Clone()
 for h in gs[1:]:g=g.Union(h)
 if not g.IsValid():g=g.MakeValid()
 assert g.GetGeometryName() in ('POLYGON','MULTIPOLYGON') and g.IsValid() and not g.IsEmpty();return g
s=osr.SpatialReference();s.ImportFromEPSG(25830);w=osr.SpatialReference();w.ImportFromEPSG(4326)
for r in (s,w):r.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
ct=osr.CoordinateTransformation(s,w)
def rect(x,y,X,Y):
 p=[ct.TransformPoint(a,b) for a in (x,X) for b in (y,Y)]
 return [math.floor(min(i[0] for i in p)*1e4)/1e4,math.floor(min(i[1] for i in p)*1e4)/1e4,math.ceil(max(i[0] for i in p)*1e4)/1e4,math.ceil(max(i[1] for i in p)*1e4)/1e4]
def rr(x):return [rr(i) for i in x] if isinstance(x,list) else round(x,5)
def vector(g,src,note):
 a=g.Clone();a.Transform(ct);e=a.GetEnvelope();b=[math.floor(e[0]*1e5)/1e5,math.floor(e[2]*1e5)/1e5,math.ceil(e[1]*1e5)/1e5,math.ceil(e[3]*1e5)/1e5]
 a=g.SimplifyPreserveTopology(5);assert a.IsValid();a.Transform(ct);j=json.loads(a.ExportToJson());j['coordinates']=rr(j['coordinates']);return dict(bounds=b,geometry=j,source=src,precision='vector oficial simplificado (orientativo)',attribution='Comunidad de Madrid, IDEM, CC BY 4.0; simplificación 5 m, EPSG:25830 a EPSG:4326',note=note)
base=json.loads((P/'area-geometries.json').read_text());base={k:v for k,v in base.items() if k not in {'ZONA-MONTE','ZONA-GUADARRAMA','ZONA-ROMANILLOS','ZONA-MILAGROSA'}};D=dict(base)
m=[f for f in F['m'] if f['properties']['CD_INE']=='28022' and f['properties']['DS_NOMBRE']=='Boadilla del Monte'];assert len(m)==1;mun=geom(m[0]);assert 46e6<mun.GetArea()<49e6
f=[f for f in F['b'] if f['properties']['CD_UP']==179 and f['properties']['DS_NOMBRE']=='Monte de Boadilla' and f['properties']['DS_MUNICIPIO']=='Boadilla del Monte'];assert len(f)==1;b=geom(f[0]);assert 3.1e6<b.GetArea()<3.4e6; bc=b.Intersection(mun);assert bc.GetArea()>.98*b.GetArea()
D['ZONA-MONTE']=vector(bc,U['b'],'Monte de Utilidad Pública 179, Monte de Boadilla Norte y Sur; no todo el conjunto forestal de Boadilla y Las Encinas. La ficha regional indica que no está deslindado. Contorno orientativo.')
assert {f['properties']['CD_TIPO_ZONA'] for f in F['g']}=={'1','2','3'};park=union([geom(f) for f in F['g']]).Intersection(mun);assert 8e6<park.GetArea()<25e6
D['ZONA-GUADARRAMA']=vector(park,U['g'],'Unión de las tres zonas del Parque Regional del Curso Medio del río Guadarrama recortada al término municipal INE 28022. No representa todo el parque; contorno orientativo.')
rf={f['id']:f for f in F['r']}; ids=['IDEM_MA_MONTES_PRESERVADOS.694','IDEM_MA_MONTES_PRESERVADOS.710'];rg=[geom(rf[k]).Intersection(mun) for k in ids];assert 600e4<rg[0].GetArea()<650e4 and 36e4<rg[1].GetArea()<42e4;e=union(rg).GetEnvelope()
D['ZONA-ROMANILLOS']=dict(bounds=rect(e[0]-75,e[2]-75,e[1]+75,e[3]+75),source='https://ayuntamientoboadilladelmonte.org/sites/default/files/agenda_urbana_de_boadilla_del_monte.pdf#page=18',precision='encuadre aproximado de montes preservados (no límite de finca)',attribution='Comunidad de Madrid, IDEM CC BY 4.0; mapa Agenda Urbana, Ayuntamiento',note='Encuadre de los montes preservados occidentales identificados como Romanillos en la Agenda Urbana (figura 5: MP 603 y 630). No se ha verificado el perímetro íntegro de la finca ni se dibuja como polígono.',sources=[U['r']])
parts=sorted((b.GetGeometryRef(i) for i in range(b.GetGeometryCount())),key=lambda g:g.GetArea());assert len(parts)==2;pix=[(293,431,503,582),(334,620,736,997)];sc=[]
for g,(l,t,r,bb) in zip(parts,pix):e=g.GetEnvelope();sc.extend([(e[1]-e[0])/(r-l),(e[3]-e[2])/(bb-t)])
S=sum(sc)/len(sc);xs=[];ys=[]
for g,(l,t,r,bb) in zip(parts,pix):e=g.GetEnvelope();xs.extend([e[0]-S*l,e[1]-S*r]);ys.extend([e[3]+S*t,e[2]+S*bb])
X=sum(xs)/len(xs);Y=sum(ys)/len(ys);res=max([abs(v-X) for v in xs]+[abs(v-Y) for v in ys]);assert 5.9<S<6.2 and res<35,(S,res)
l,t,r,bb=(324,644,412,712);margin=15;q=(X+S*(l-margin),Y-S*(bb+margin),X+S*(r+margin),Y-S*(t-margin));assert all(q[0]<=x<=q[2] and q[1]<=y<=q[3] for x,y in ((426441,4474063),(426450,4474053)))
pdf='https://ayuntamientoboadilladelmonte.org/sites/default/files/alta_proyecto_ordenacion_monte_boadilla_ene_2020_2.pdf'
D['ZONA-MILAGROSA']=dict(bounds=rect(*q),source=pdf+'#page=51',precision='encuadre aproximado del proyecto de ordenación forestal (no límite)',attribution='Ayuntamiento de Boadilla del Monte y Comunidad de Madrid, proyecto de ordenación 2020–2029; controles geográficos IDEM CC BY 4.0',note='Encuadre visual del plano forestal, con margen aproximado de 90 m contrastado con coordenadas publicadas de edificaciones de La Milagrosa. No equivale al perímetro de la finca UE-14 ni a una delimitación catastral.',sources=[pdf+'#page=17',pdf+'#page=53',U['b']])
keys={'ZONA-MONTE','ZONA-GUADARRAMA','ZONA-ROMANILLOS','ZONA-MILAGROSA'};assert set(D)-set(base)==keys and all(D[k]==v for k,v in base.items()) and 'SIN-AMBITO' not in D
for k in keys:
 d=D[k];x,y,X,Y=d['bounds'];assert -4.02<x<X<-3.80 and 40.35<y<Y<40.49
 def pts(v):
  if isinstance(v[0],(int,float)):yield v
  else:
   for e in v:yield from pts(e)
 if 'geometry' in d:assert all(x<=a<=X and y<=b<=Y for a,b in pts(d['geometry']['coordinates']))
 print(k,d['bounds'],d['precision'])
print('OK',len(D),'entries; Monte ha',bc.GetArea()/1e4,'park ha',park.GetArea()/1e4,'Milagrosa control residual m',res)
(P/'area-geometries.json').write_text(json.dumps(D,ensure_ascii=False,separators=(',',':'))+'\n')
