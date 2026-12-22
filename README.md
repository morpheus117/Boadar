# Boadar

Radar público de información urbanística, ambiental y de movilidad de Boadilla del Monte.

## Funcionamiento

- El panel estático se publica en GitHub Pages, sin inicio de sesión para la consulta pública.
- GitHub Actions consulta los índices públicos incluidos en el código a las 09:37 UTC (10:37 en horario de invierno peninsular), aproximadamente. También se puede ejecutar manualmente.
- El fichero público `radar-feed.json` contiene metadatos seleccionados, enlaces a fuentes oficiales, histórico de versiones y estado de cada consulta. El panel carga esa edición en directo desde el repositorio. La automatización de la consulta no envía notificaciones.
- `areas.json` contiene áreas y sectores documentados en el PGOU de Boadilla del Monte, con enlaces a las fuentes; los documentos con asignación territorial incierta no se atribuyen a una zona por conjetura.

## Cobertura y fiabilidad

El radar no es un registro oficial ni una revisión exhaustiva. La búsqueda automática examina índices y documentos seleccionados; puede pasar por alto publicaciones, cambios no visibles desde los índices o archivos que no se puedan extraer. El estado de una fuente debe interpretarse junto a su última consulta correcta. La falta de coincidencias no equivale a falta de novedades en todo el municipio. El registro inicial de una fuente no es una novedad; solo los cambios posteriores se marcan como detectados. La fecha de detección no equivale siempre a la fecha de publicación. La valoración automática de impacto no sustituye a un estudio técnico ni a una resolución administrativa.

No se publican datos personales, listados de solicitantes, textos completos de expedientes ni credenciales. Para información precisa, consulta el enlace oficial. El panel de administración y la incorporación de fuentes adicionales requieren desarrollo y autorización independientes.

## Pruebas

```sh
python3 test_areas.py
python3 test_collectors.py
python3 test_refresh.py
node test_panel.cjs
```
