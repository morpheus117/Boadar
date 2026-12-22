import json,math,re,tempfile,urllib.request,zipfile,io
from pathlib import Path
from osgeo import ogr,osr
P=Path(__file__).parent
PDF='https://ayuntamientoboadilladelmonte.org/sites/default/files/plano_05_ambitos_y_ah_abr2015.pdf'
FEED='https://idem.comunidad.madrid/recursos_cat_geo/Catalogo/atom/dataset_feeds/planeamiento/vpla_pgmodesref_28022.xml'
ZIP='https://idem.comunidad.madrid/recursos_cat_geo/Catalogo/recursos/Planeamiento/Municipios/vpla_pgmodesref.tm.28022.zip'
# Pixel bounds visually measured on O.5 (north up, 1550x1095 px, 0.65px/point).
B={1:(775,625,877,758),2:(815,640,879,717),3:(740,662,805,760),4:(750,725,834,790),5:(690,611,784,793),6:(538,605,695,798),7:(590,441,940,790),8:(1043,800,1163,888),9:(530,44,790,213),10:(610,180,813,320),11:(415,205,737,474),12:(658,306,811,563),13:(775,465,851,544),14:(832,329,892,477),15:(337,218,541,416),16:(444,471,610,609),17:(1008,575,1199,804),18:(925,202,1010,312),19:(864,490,981,581),20:(946,536,1009,588),21:(900,780,951,830),22:(927,765,968,803),23:(499,661,548,701),24:(487,646,521,685),25:(948,783,1066,857),26:(411,533,480,616),27:(849,700,980,767),28:(709,818,1120,922),29:(734,786,896,888),30:(334,357,416,441),31:(352,394,457,503),32:(736,258,807,347),33:(820,200,892,265),34:(457,396,550,492),35:(707,519,771,620),36:(754,541,789,585),37:(367,455,461,568),38:(411,551,595,724),39:(808,867,902,919),40:(778,710,888,795),41:(808,763,885,793),42:(1120,540,1160,592)}
C=[((529,46,605,155),(423118.22,4477830.15,423773.79,4478780.05)),(B[30],(421412.20,4475346.34,422126.72,4476077.60)),(B[31],(421573.50,4474816.54,422487.68,4475759.53)),(B[25],(426740.75,4471731.36,427774.13,4472376.01)),((79,46,1197,1053),(419195.21875,4470038.5,428906.1875,4478781.0))]
S=16000*.0254/72/.65
xv=[];yv=[]
for (l,t,r,b),(w,s,e,n) in C:
 xv += [w-S*l,e-S*r]; yv += [n+S*t,s+S*b]
X=sum(xv)/len(xv);Y=sum(yv)/len(yv)
res=max([abs(v-X) for v in xv]+[abs(v-Y) for v in yv]); print('Georegistration nominal scale',S,'origin',X,Y,'control max axis residual metres',res)
assert res < 35
utm=osr.SpatialReference();utm.ImportFromEPSG(25830);wgs=osr.SpatialReference();wgs.ImportFromEPSG(4326)
for r in (utm,wgs):r.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
ct=osr.CoordinateTransformation(utm,wgs)
def wgsbounds(w,s,e,n):
 c=[ct.TransformPoint(x,y) for x in (w,e) for y in (s,n)]
 return [math.floor(min(x[0] for x in c)*1e4)/1e4,math.floor(min(x[1] for x in c)*1e4)/1e4,math.ceil(max(x[0] for x in c)*1e4)/1e4,math.ceil(max(x[1] for x in c)*1e4)/1e4]
def approx(box,note='Encuadre visual con margen; no delimita parcelas ni límites jurídicos.'):
 l,t,r,b=box; m=12
 return dict(bounds=wgsbounds(X+S*(l-m),Y-S*(b+m),X+S*(r+m),Y-S*(t-m)),source=PDF,precision='encuadre aproximado del plano O.5 (no límite)',note=note)
D={f'AH-{n:02}':approx(box,'Área discontinua; encuadre de las piezas visibles, no límite.' if n in (1,4,7,12,27,28) else 'Encuadre visual con margen; no delimita parcelas ni límites jurídicos.') for n,box in B.items()}
D['MUNICIPIO']=dict(bounds=wgsbounds(419195.21875,4470038.5,428906.1875,4478781),source=FEED,precision='encuadre de cartografía regional (no límite)',attribution='Comunidad de Madrid, IDEM/SIT, CC BY 4.0')
D['SUZS-1']=approx((529,46,605,155));D['SUZNS']=approx((797,910,1016,1054))
def union_bounds(ids):
 b=[D[id]['bounds'] for id in ids]; return [min(x[0] for x in b),min(x[1] for x in b),max(x[2] for x in b),max(x[3] for x in b)]
for k,ids in [('ZONA-FRESNOS',['AH-32','AH-33']),('ZONA-PRADO-ESPINO',['AH-08','AH-25'])]:
 D[k]=dict(bounds=union_bounds(ids),source=PDF,precision='encuadre aproximado del plano O.5 (no límite)',note='Zona general; encuadre de ambos subámbitos, no implica afección a ambos.')
def areaid(name):
 n=(name or '').upper(); m=re.match(r'(AH|AD|AU|SUZS)-?(\d+)\b',n)
 if m:
  a,b=m.groups(); v=int(b);return f'AH-{v:02}' if a=='AH' else f'{a}-{v}'
 return {'SG-10 ZONA SUR':'SUB-AH07-SG10','UE-2 OLIVAR 3ª FASE':'SUB-AH26-UE2','UE-5 JARDÍN IGLESIA':'SUB-AH01-UE5','UE-6 PARQUE ESCUELA INFANTIL':'SUB-AH03-UE6','UE-7 CENTRO COMERCIAL LAS ERAS':'SUB-AH03-UE7'}.get(n)
def vector(id,geoms):
 g=geoms[0].Clone()
 for o in geoms[1:]:g=g.Union(o)
 if not g.IsValid():g=g.MakeValid()
 if g.GetGeometryName() not in ('POLYGON','MULTIPOLYGON'):return
 orig=g.Clone();orig.Transform(ct);e=orig.GetEnvelope()
 shp=g.SimplifyPreserveTopology(5)
 if not shp or not shp.IsValid() or shp.IsEmpty():shp=g
 shp.Transform(ct); geo=json.loads(shp.ExportToJson())
 def rounded(x):return [rounded(y) for y in x] if isinstance(x,list) else round(x,5)
 geo['coordinates']=rounded(geo['coordinates'])
 D[id]=dict(bounds=[math.floor(e[0]*1e5)/1e5,math.floor(e[2]*1e5)/1e5,math.ceil(e[1]*1e5)/1e5,math.ceil(e[3]*1e5)/1e5],geometry=geo,source=FEED,precision='vector oficial simplificado (orientativo)',attribution='Comunidad de Madrid, Área de Planificación Territorial, IDEM/SIT, CC BY 4.0; simplificación 5 m y transformación EPSG:25830 a EPSG:4326',note='Planeamiento general original; puede incluir redes adscritas según la capa. No tiene valor jurídico ni acredita el estado de ejecución.')
try:
 with urllib.request.urlopen(ZIP,timeout=60) as r:b=r.read(100_000_001)
 if len(b)>100_000_000:raise ValueError('Descarga excede máximo')
 with tempfile.TemporaryDirectory() as tmp:
  name='vpla_pg_28022_gpkg.gpkg';z=zipfile.ZipFile(io.BytesIO(b)); zi=z.getinfo(name)
  if zi.file_size>50_000_000: raise ValueError('Archivo excede máximo')
  path=Path(tmp)/name;path.write_bytes(z.read(zi));ds=ogr.Open(str(path));layer=ds.GetLayerByName('VPLA_AMBITOS'); assert layer.GetSpatialRef().GetAuthorityCode(None)=='25830'
  groups={}
  for f in layer:
   assert f['DS_MUNICIPIO']=='BOADILLA DEL MONTE';k=areaid(f['DS_NOMB_AMB']);g=f.GetGeometryRef()
   if k and g and not g.IsEmpty():groups.setdefault(k,[]).append(g.Clone())
  for k,gs in groups.items():vector(k,gs)
  layer=ds.GetLayerByName('VPLA_CLASIFICACION');sg=[]
  for f in layer:
   if 'NO SECTORIZADO' in str(f['DS_CLASIF_DET']).upper() or str(f['CD_SIGLAS']).upper()=='SUZNS': sg.append(f.GetGeometryRef().Clone())
  if sg:vector('SUZNS',sg)
  ds=None
except Exception as e: print('Regional vector unavailable; fallback framing preserved:',type(e).__name__,str(e))
for k,d in D.items():
 b=d['bounds'];assert -4.02<b[0]<b[2]<-3.80 and 40.35<b[1]<b[3]<40.49,(k,b)
 if 'geometry' in d: assert d['geometry']['type'] in ('Polygon','MultiPolygon')
assert all(f'AH-{i:02}' in D for i in range(1,43));print('Entries',len(D),'vectors',sum('geometry' in d for d in D.values()))
(P/'area-geometries.json').write_text(json.dumps(D,ensure_ascii=False,separators=(',',':'))+'\n')
