"""Conservative textual geographic tagging for the official Boadilla catalog.

This is not geocoding or a determination of impact. A positive tag means a
named area/code was found in the document (or its verified parent area).
Unknown and explicitly town-wide are different categories.
"""
import json
from pathlib import Path
import re
import unicodedata

CATALOG = json.loads(Path(__file__).with_name('areas.json').read_text(encoding='utf-8'))
BY_ID = {a['id']: a for a in CATALOG}
BY_NAME = {a['name']: a for a in CATALOG}

def fold(text):
    # NFKD normalizes masculine/feminine ordinal indicators to o/a.
    return ''.join(c for c in unicodedata.normalize('NFKD',str(text).lower())
                   if not unicodedata.combining(c)).replace('‐','-').replace('‑','-').replace('–','-').replace('—','-')

def code_pattern(code):
    m=re.fullmatch(r'([A-Z]+)-?(\d+)(?:\.(\d+))?',code.upper())
    if not m: return re.compile(r'(?!)')
    prefix,num,sub=m.groups()
    tail=(r'\s*[.,]\s*0*'+str(int(sub))) if sub else ''
    # A parent code cannot match a longer/different number, including 4.1.
    return re.compile(r'(?<!\w)'+prefix.lower()+r'\s*[-–]?\s*0*'+str(int(num))+tail+r'(?![\w]|[.,]\s*\d)')

def text_pattern(alias):
    # Flexible punctuation only between the words already in official aliases.
    tokens=re.findall(r'\w+',fold(alias))
    return re.compile(r'(?<!\w)'+r'[\s./,;–-]+'.join(map(re.escape,tokens))+r'(?!\w)') if tokens else re.compile(r'(?!)')

# Match a longer subarea name before a shorter parent/duplicate phrase:
# "Olivar de Mirabal, tercera fase" is not AH-16 and "Norte Bonanza" is not AH-09.
PHASE=r'(?:3\s*\.?\s*a?\s*\.?|iii|tercera)'
OLIVAR=r'(?:el\s+)?olivar(?:\s+de\s+mirab[ae]l|\s+de\s+miraval)?'
FLEX=r'[\s,;./-]+'
PHASE3=re.compile(r'(?<!\w)'+OLIVAR+FLEX+r'(?:'+PHASE+r'\s*fase|fase\s*'+PHASE+r')(?!\w)')
# Also recognize the official compact shorthand "Olivar III" / "Olivar 3".
PHASE3_SHORT=re.compile(r'(?<!\w)'+OLIVAR+FLEX+r'(?:iii|3\s*\.?\s*a)(?!\w)')
PARENT_CODE=re.compile(r'(?<!\w)(?:area|ambito)\s+homogene[ao]\s*(?:n\s*\.?\s*o?\s*\.?\s*)?0*(\d{1,2})(?!\d)')

MUNICIPAL_SCOPE=re.compile(r'\b(?:boadilla(?:\s+del\s+monte)?|aytoboadilla)\b')
ALL_SCOPE=re.compile(r'\b(?:todo\s+(?:el\s+)?(?:municipio|termino municipal)|toda\s+boadilla|todo\s+boadilla|en\s+el\s+conjunto\s+del\s+municipio|municipio\s+en\s+su\s+conjunto|en\s+todas\s+las\s+(?:urbanizaciones|zonas|areas|barriadas)|todos\s+los\s+(?:barrios|ambitos|distritos))\b')
TOPIC_RULES=(
    ('Ambiente y arbolado',re.compile(r'\b(?:ambient\w*|arbol\w*|forest\w*|reforest\w*|tala\w*|medio\s+ambiente|ruido\w*|inund\w*|contamina\w*|biodiversidad|zona\w*\s+verde\w*|residuos?|saneamiento|depura\w*|conservacion\s+del\s+monte|proteccion\s+del\s+monte)\b')),
    ('Movilidad e infraestructuras',re.compile(r'\b(?:movilidad\w*|carretera\w*|ferrovi\w*|metro\s+ligero|ml-?3|infraestructura\w*|carril\s+bici|ciclista\w*|viari\w*|trafico\w*|autobus\w*|transporte\s+publico|aparcamiento\w*|estacionamiento\w*|asfalt\w*|paviment\w*|accesos?|pasarela\w*|puentes?|rotonda\w*|m-?5(?:0|13|11)|m-?40|alumbrado\s+publico)\b')),
    ('Urbanismo y vivienda',re.compile(r'\b(?:urban\w*|planeam\w*|reparcel\w*|parcel\w*|dotacional\w*|demanial\w*|viviend\w*|edificab\w*|edifica\w*|licitacion\s+de\s+obras|obras?\b|equipamiento\w*|pgou|plan\s+(?:parcial|especial|general)|estudio\s+de\s+detalle|cesion\s+(?:de\s+)?(?:suelo|terreno\w*|parcel\w*)|expropi\w*|licencia\s+(?:de\s+)?obras?)\b')),
)

# Generic aliases unsafe without an exact identifier/qualified site phrase.
# Plan data retains the official display name; the matcher remains conservative.
SKIP_ALIASES={'polideportivo municipal'}
# Codes omitted from a given entry are intentionally ambiguous across AH/sector:
# SG-2 (AH40/AH41), UE-2 (without AH26 context), SUR-7 (AH32/AH33; aggregate only).
ALIASES=[]
CODES=[]
for item in CATALOG:
    id=item['id']
    if item['kind']=='general': continue
    for alias in item['aliases']:
        if alias in SKIP_ALIASES: continue
        ALIASES.append((id,alias,text_pattern(alias)))
    if item['kind'] in ('ah','ad','au','sector'):
        CODES.append((id,code_pattern(id)))
    for code in item['codes']:
        CODES.append((id,code_pattern(code)))

def classify_areas(text, *, municipality_relevant=False):
    """Return canonical area names. Pass municipality_relevant for known local source."""
    t=fold(text)
    if not municipality_relevant and not MUNICIPAL_SCOPE.search(t): return []
    found=set()
    for id,pat in CODES:
        if pat.search(t): found.add(id)
    # Exact long form area IDs e.g. "área homogénea n.º 38".
    for m in PARENT_CODE.finditer(t):
        k=f'AH-{int(m.group(1)):02}'
        if k in BY_ID: found.add(k)
    matches=[]
    for p in (PHASE3,PHASE3_SHORT):
        for m in p.finditer(t):
            matches.append((m.start(),m.end(),'AH-26'))
    for id,alias,p in ALIASES:
        for m in p.finditer(t):
            # "Los Fresnos a Valenoso" is a direction, not subdivision A.
            # Only uppercase A/B or an explicit code should claim subdivision.
            if id in {'AH-32','AH-33','AH-05','AH-06'} and re.search(r'\b[ab]$',alias):
                original=str(text)
                # Compare original case at end where case-folding didn't change indices
                # (ordinary accented Spanish letters stay one code point).
                if len(original)==len(t) and original[m.end()-1] not in 'AB':
                    continue
            matches.append((m.start(),m.end(),id))
    used=[]
    # Sort overlapping matches by specificity, then deterministic id; disjoint
    # area mentions can describe a connection spanning multiple zones.
    for start,end,id in sorted(matches,key=lambda x:(-(x[1]-x[0]),x[0],x[2])):
        if any(start<b and a<end for a,b in used): continue
        used.append((start,end)); found.add(id)
    if 'AH-26' in found and code_pattern('UE-2').search(t):
        found.add('SUB-AH26-UE2')
    if 'AH-07' in found and code_pattern('SG-10').search(t) and re.search(r'\bzona\s+sur\b',t):
        found.add('SUB-AH07-SG10')
    # Parent relationship from definitive fichas; no spatial inference.
    for id in tuple(found):
        found.update(BY_ID[id].get('parents',[]))
    # If the text specifies an AH identity, avoid leaving a weaker redundant
    # ambiguous-label tag for the same place. It doesn't mean other AHs apply.
    if found & {'AH-08','AH-25','AD-1'}: found.discard('ZONA-PRADO-ESPINO')
    if found & {'AH-32','AH-33'}: found.discard('ZONA-FRESNOS')
    if ALL_SCOPE.search(t): found.add('MUNICIPIO')
    if not found: found.add('SIN-AMBITO')
    return [item['name'] for item in CATALOG if item['id'] in found]

def classify(text, municipal=False):
    """Return (canonical area labels, one broad topic or None)."""
    t=fold(text)
    if not municipal and not MUNICIPAL_SCOPE.search(t): return [],None
    topic=next((topic for topic,pattern in TOPIC_RULES if pattern.search(t)),None)
    if not topic: return [],None
    return classify_areas(text,municipality_relevant=municipal),topic
