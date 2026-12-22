from areas import classify,classify_areas,CATALOG,BY_ID
import unittest

class AreaTests(unittest.TestCase):
    def names(self,s,municipal=False):
        return set(classify(s,municipal=municipal)[0])
    def test_complete(self):
        self.assertEqual({a['id'] for a in CATALOG if a['kind']=='ah'}, {f'AH-{i:02}' for i in range(1,43)})
        self.assertEqual(len(BY_ID),len(CATALOG))
        self.assertTrue(all(a['source'].startswith('https://ayuntamientoboadilladelmonte.org/') for a in CATALOG))
        for a in (a for a in CATALOG if a['kind']=='ah'):
            self.assertIn(a['name'],self.names(f'Aprobación urbanística en Boadilla: {a["id"]}'))
    def test_multi(self):
        self.assertEqual(self.names('Obras de conexión entre Valenoso y El Olivar de Mirabal, 3.ª fase, Boadilla del Monte'),{'Valenoso','El Olivar de Mirabal, 3.ª fase'})
        self.assertEqual(self.names('Boadilla: conexión viaria entre AH-38 y AH 26'),{'Valenoso','El Olivar de Mirabal, 3.ª fase'})
        self.assertEqual(self.names('Obras entre Valdenoso y Valenoso en Boadilla'),{'Valenoso'})
    def test_codes(self):
        self.assertEqual(self.names('Boadilla: cesión de parcela, área homogénea n.º 38'),{'Valenoso'})
        self.assertEqual(self.names('Boadilla: obra prevista en SUR-4.1'),{'Área Sur 1'})
        self.assertEqual(self.names('Boadilla: obra prevista en SUR-4.2'),{'Área Sur 2'})
        self.assertEqual(self.names('Boadilla: obra prevista en SUR-4.12'),{'Ámbito no determinado'})
        self.assertEqual(self.names('Boadilla: obra prevista en AH-380'),{'Ámbito no determinado'})
        self.assertEqual(self.names('Boadilla: obra prevista en UR-15'),{'El Olivar de Mirabal'})
        self.assertEqual(self.names('Boadilla: obra prevista en SG-2'),{'Ámbito no determinado'})
        self.assertEqual(self.names('Boadilla: obra prevista en UE-2'),{'Ámbito no determinado'})
    def test_parent(self):
        self.assertEqual(self.names('Proyecto urbanístico AD-1 Sureste Prado del Espino, Boadilla'),{'AD-1 · Sureste Prado del Espino','Área Sur 1'})
        self.assertEqual(self.names('Boadilla: actuación urbanística AD-5 Dotacional Montepríncipe'),{'AD-5 · Dotacional Montepríncipe','Hospital (Montepríncipe)'})
        self.assertEqual(self.names('Boadilla urbanismo AH-26, UE-2'),{'El Olivar de Mirabal, 3.ª fase','Unidad de ejecución UE-2 · Olivar 3.ª fase'})
    def test_ambiguity(self):
        self.assertEqual(self.names('Boadilla: obras en Los Fresnos'),{'Los Fresnos (sin subámbito precisado)'})
        self.assertEqual(self.names('Boadilla: obras en Los Fresnos B'),{'Los Fresnos B'})
        self.assertEqual(self.names('Boadilla: camino entre Los Fresnos a Valenoso, obras'),{'Los Fresnos (sin subámbito precisado)','Valenoso'})
        self.assertEqual(self.names('Boadilla: obras en AH25, Prado del Espino'),{'Prado del Espino (SUR-1)'})
        self.assertEqual(self.names('Boadilla: obras en Prado del Espino'),{'Prado del Espino (sin subámbito precisado)'})
        self.assertEqual(self.names('Boadilla: informe ambiental Norte Bonanza'),{'Norte Bonanza'})
        self.assertEqual(self.names('Boadilla: hospital Montepríncipe, obras'),{'Hospital (Montepríncipe)'})
        self.assertEqual(self.names('Boadilla: obras en Monte de Boadilla'),{'Monte de Boadilla'})
    def test_scope_and_topic(self):
        self.assertEqual(classify('Obras en urbanización Valenoso de Sevilla'),([],None))
        self.assertEqual(classify('Boadilla, premio deportivo Valenoso'),([],None))
        self.assertEqual(self.names('Boadilla del Monte, obras de mejora en todo el municipio'),{'Todo el municipio'})
        self.assertEqual(self.names('Boadilla del Monte, obras de mejora'),{'Ámbito no determinado'})
        self.assertEqual(self.names('Obras urbanización Valdecabañas',True),{'Valdecabañas'})
        self.assertEqual(self.names('Boadilla del Monte, plan de vivienda para todo el término municipal con actuación en Valenoso'),{'Todo el municipio','Valenoso'})
    def test_variants(self):
        for label in ('Olivar 3ª Fase','Olivar de Mirabal tercera fase','Olivar de Miraval fase III','El Olivar de Mirabal, 3.ª fase','Olivar III'):
            self.assertEqual(self.names('Boadilla: obras en '+label),{'El Olivar de Mirabal, 3.ª fase'},label)

if __name__=='__main__': unittest.main()
