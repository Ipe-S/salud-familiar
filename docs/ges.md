# Catálogo GES: cómo actualizarlo

El seguimiento GES usa un catálogo con el **número, el nombre y el enlace oficial** de cada problema de salud garantizado. La app no calcula derechos ni plazos: cada fecha límite la ingresa la familia desde su documentación (constancia GES, carta del prestador), con su origen.

## Versión cargada

| Campo | Valor |
| --- | --- |
| Versión | `2025-12` |
| Decreto | Decreto Supremo N°29, de 2025, de los Ministerios de Salud y de Hacienda |
| Vigente desde | 01-12-2025 |
| Problemas | 90 |
| Fuente | https://auge.minsal.cl/ (listado completo) |
| Respaldo normativo | Circular IF N°517 de la Superintendencia de Salud, que actualiza las 90 patologías |
| Verificado | 29-12-2026 |

El archivo está en `server/app/ges/catalogos/ges-2025.json` y se carga solo al aplicar las migraciones.

## Cuándo actualizarlo

Cuando se publique un nuevo decreto GES (en general cada 3 años) o la Superintendencia informe cambios en el listado.

## Pasos

1. Abre el listado oficial en https://auge.minsal.cl/ y la circular correspondiente en https://www.superdesalud.gob.cl/.
2. Copia `ges-2025.json` con un nombre nuevo, por ejemplo `ges-2028.json`, y actualiza:
   - `version`: un nombre nuevo, por ejemplo `2028-12`.
   - `decreto`, `vigente_desde` (AAAA-MM-DD), `fuente`, `fuente_normativa` y `verificado` (la fecha de hoy).
   - `problemas`: número, nombre y enlace de cada uno, numerados desde 1 sin saltos. **No agregues plazos**: el cargador rechaza cualquier otro campo.
3. Compara la cantidad y los nombres con la fuente oficial, uno por uno.
4. Cárgalo en el servidor:
   ```bash
   cd /mnt/datos/salud-familiar/repo/deploy
   docker compose cp ../server/app/ges/catalogos/ges-2028.json api:/tmp/ges.json
   docker compose exec api python -m app.cli cargar-catalogo-ges /tmp/ges.json
   ```
   Debe responder `Catálogo GES 2028-12 cargado: N problemas, ahora vigente.`
5. Para revisarla antes de activarla, agrega `--sin-activar`.

Los casos registrados conservan la versión del catálogo con que se crearon; los casos nuevos usan la versión vigente.

## Probar con una versión ficticia

La prueba `server/tests/test_ges.py::test_cargar_una_version_de_prueba_desde_la_linea_de_comandos` carga una versión de dos problemas ficticios, comprueba que pasa a ser la vigente, que los casos anteriores mantienen su versión y que se rechazan una versión repetida y una numeración con saltos.
