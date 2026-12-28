# Proposal

## Why

En una urgencia o consulta con un médico nuevo, la familia necesita mostrar antecedentes al instante. Además, muchas atenciones en Chile tienen plazos garantizados por el GES que se pierden de vista si nadie les hace seguimiento.

Depende de `fundacion-familiar` y `atenciones-y-medicamentos`.

## What Changes

- Archivo de recetas, órdenes, resultados, epicrisis, bonos y licencias, cargados desde la cámara o en PDF.
- Ficha de emergencia disponible sin conexión.
- Seguimiento de garantías GES y sus plazos.
- Resumen de salud en PDF para compartir con un profesional, y exportación completa.

## Capabilities

### New Capabilities

- `medical-documents`: carga, clasificación y consulta de documentos de salud.
- `emergency-card`: ficha mínima de emergencia disponible sin conexión.
- `ges-tracking`: seguimiento de casos y plazos GES.
- `data-export`: resúmenes para profesionales y exportación de los datos familiares.

### Modified Capabilities

Ninguna.

## Impact

- API: módulos `documentos` y `ges`; volumen cifrado de documentos.
- Android: cámara y selector de archivos.
- Respaldo: aumenta el tamaño; hay que revisar el espacio de la copia externa.
