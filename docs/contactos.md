# Catálogo de contactos

La app muestra estos canales cuando un retiro queda "sin stock" y en la lista de contactos. Cada dato guarda la página oficial donde se verificó y la fecha de revisión. Pasados 12 meses sin revisión, la app advierte que puede estar desactualizado.

## Catálogo inicial (verificado el 29-12-2026)

| Canal | Tipo | Teléfono | Verificado en |
| --- | --- | --- | --- |
| Salud Responde | Orientación | 600 360 7777 | https://saludresponde.minsal.cl/ |
| Fonasa | Orientación | 600 360 3000 | https://sucursalserviciosweb.fonasa.cl/inicio/inicio |
| Superintendencia de Salud | Reclamo | 600 836 9000 | https://www.supersalud.gob.cl/portal/w3-channel.html |
| SAMU | Urgencia | 131 | https://saludresponde.minsal.cl/fiestas-patrias-samu/ |
| Línea de prevención del suicidio | Urgencia | *4141 | https://portalsaluddigital.minsal.cl/teleasistencia/4141-linea-prevencion-del-suicidio/ |

## Revisión anual

1. Abre cada página de la columna "Verificado en" y confirma el número.
2. Actualízalo con **PUT /contactos/{contacto_id}** (administrador), con la fecha de hoy en `revisado`.
3. Agrega los canales propios de la familia con **POST /contactos**, por ejemplo la OIRS del CESFAM o la farmacia comunal, siempre con la página oficial como `fuente`.
