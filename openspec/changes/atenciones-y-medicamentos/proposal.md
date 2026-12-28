# Proposal

## Why

Los olvidos más costosos para la familia son perder una hora, llegar sin la preparación de un examen, quedarse sin un medicamento o dejar vencer una receta. Este cambio entrega el valor central de la aplicación: que la persona correcta se entere a tiempo.

Depende de `fundacion-familiar`.

## What Changes

- Agenda familiar de controles, consultas, terapias, exámenes y procedimientos.
- Seguimiento de interconsultas en espera, órdenes pendientes y próximos controles por agendar.
- Medicamentos con horarios, stock y confirmación de tomas.
- Retiro de medicamentos en CESFAM, hospital o farmacia, con vencimiento de receta y falta de stock.
- Avisos con escalamiento a los cuidadores.
- Uso sin conexión y sincronización posterior.

## Capabilities

### New Capabilities

- `care-events`: atenciones de salud, su preparación, acompañantes y resultados pendientes.
- `medications`: tratamientos, horarios, tomas y stock en casa.
- `medication-pickups`: recetas y retiros de medicamentos.
- `notifications`: recordatorios, escalamiento y preferencias de aviso.
- `offline-sync`: consulta y registro sin conexión con sincronización posterior.

### Modified Capabilities

Ninguna.

## Impact

- API: módulos `atenciones`, `medicamentos` y `avisos`; tareas nuevas en el worker.
- Android: permisos de notificaciones y alarmas exactas.
- Servicio externo nuevo: Firebase Cloud Messaging, sin datos de salud en los mensajes.
