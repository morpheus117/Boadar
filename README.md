# BoaRadar

Radar público de información urbanística, ambiental y de movilidad de Boadilla del Monte.

## Funcionamiento

- El panel estático se publica en GitHub Pages, sin inicio de sesión para la consulta pública.
- GitHub Actions consulta los índices públicos incluidos en el código a las 09:37 y 12:17 UTC (10:37 y 13:17 en horario de invierno peninsular), aproximadamente; GitHub puede retrasar o no ejecutar una cita programada. También se puede ejecutar manualmente.
- El fichero público `radar-feed.json` contiene metadatos seleccionados, enlaces a fuentes oficiales, histórico de versiones y estado de cada consulta. El panel carga esa edición en directo desde el repositorio. La automatización de la consulta no envía notificaciones.
- `areas.json` contiene áreas y sectores documentados en el PGOU de Boadilla del Monte, con enlaces a las fuentes; los documentos con asignación territorial incierta no se atribuyen a una zona por conjetura.

- El mapa usa geometrías oficiales de referencia y extensiones aproximadas derivadas del plano O.5; ajusta la vista a la selección múltiple. Al hacer clic en el plano se conserva el encuadre para seleccionar zonas distantes; el ajuste explícito y el autozoom opcional permiten centrar la selección. Los solapes ofrecen un selector accesible y el catálogo completo siempre está disponible. No delimita legalmente el suelo.

## Cobertura y fiabilidad

El radar no es un registro oficial ni una revisión exhaustiva. La búsqueda automática examina índices y documentos seleccionados; puede pasar por alto publicaciones, cambios no visibles desde los índices o archivos que no se puedan extraer. El estado de una fuente debe interpretarse junto a su última consulta correcta. Los colectores distinguen páginas sin descarga válida de respuestas recibidas sin un índice reconocible; esto no permite atribuir un fallo de descarga al proveedor ni confirmar que haya cambiado la estructura del índice. Una respuesta no verificable nunca avanza la última lectura válida. La falta de coincidencias no equivale a falta de novedades en todo el municipio. El registro inicial de una fuente se archiva como referencia, salvo consultas previas de movilidad con fecha de publicación explícita dentro de los últimos siete días. Estas se marcan como detectadas, no como normas aprobadas. La fecha de detección no equivale siempre a la fecha de publicación. La valoración automática de impacto no sustituye a un estudio técnico ni a una resolución administrativa.

La fuente Movilidad municipal incluye la primera página del [índice oficial de normativa filtrado por Movilidad](https://ayuntamientoboadilladelmonte.org/tu-ayuntamiento/normativa?tema=193&tipo=All). Lee las fichas etiquetadas como consulta previa sobre ordenanzas de movilidad/circulación o estacionamiento regulado, su fecha explícita y enlace PDF oficial; no descarga anexos, no infiere plazos ni decisiones adoptadas, y distingue documentos por URL. Las consultas antiguas se mantienen como referencia histórica. La cobertura sigue siendo parcial.

Para el seguimiento de ATL-001, el registro de ejecución de Actions incluye como máximo cuatro líneas por consulta de los índices regionales (Ambiente y Comunidad de Madrid): fuente, host oficial, instante de consulta, ordinal de página y clase de resultado fija (HTTP numérico, timeout, DNS, TLS u otros; índice verificado/no verificable). No contiene URL completa, excepciones, cabeceras ni cuerpos; no se guarda en el JSON público ni en artefactos adicionales. No se realizan reintentos extra ni se modifica la cobertura por el diagnóstico. Solo queda en los logs de ejecución existentes, sujetos a su retención normal.

No se publican datos personales, listados de solicitantes, textos completos de expedientes ni credenciales. Para información precisa, consulta el enlace oficial. El panel de administración y la incorporación de fuentes adicionales requieren desarrollo y autorización independientes.

## Pruebas

```sh
python3 test_areas.py
python3 test_collectors.py
python3 test_refresh.py
node test_panel.cjs
node test_map.cjs
```

## Cartografía

La cartografía vectorial simplificada procede de la Comunidad de Madrid (IDEM/SIT, CC BY 4.0); se ha transformado de EPSG:25830 a EPSG:4326. Para otros ámbitos, el encuadre aproximado se deriva del plano O.5 aprobado en 2015 mediante referencias de escala y controles geográficos. No sustituye a la delimitación urbanística oficial. El fichero build_map.py permite reproducir estas transformaciones con GDAL. No se asignan contornos a zonas sin geometría verificada.

Los ámbitos naturales Monte de Boadilla (MUP 179) y Parque Regional del Guadarrama (recorte al municipio) usan vectores regionales IDEM. Romanillos se encuadra a partir de los montes preservados documentados, no de todo el perímetro de la finca; La Milagrosa se encuadra a partir del proyecto forestal municipal. El script build_natural_areas.py permite reproducir estas cuatro adiciones, tras ejecutar build_map.py. El ámbito no determinado permanece seleccionable en el catálogo, sin localización falsa.

Las calles de OpenStreetMap son opcionales: tras activarlas se cargan únicamente las teselas visibles, con la misma proyección Web Mercator y encuadre que el plano local, sin iframe ni precarga. Se mantiene la caché HTTP normal del navegador y la atribución visible. Si falla el proveedor, el plano local sigue operativo. [Política de teselas](https://operations.osmfoundation.org/policies/tiles/).

En el mapa, las etiquetas se colocan con separación reservada para el tamaño móvil: se priorizan las seleccionadas y, si falta espacio, se recurre a una pequeña línea de referencia o al listado completo. El alcance de los ámbitos seleccionados se muestra en fichas compactas sin un área de desplazamiento interno. El acceso desde el filtro conduce al encabezado del mapa, plegando el filtro solo en pantallas estrechas.
