# Design

## Context

La arquitectura base está en el `design.md` de `fundacion-familiar`. Aquí se agregan la agenda, los medicamentos y los avisos. La condición principal es que un recordatorio no puede depender de que el servidor, internet o Tailscale estén activos.

## Goals / Non-Goals

**Goals:**

- Que la alarma de una toma suene en el teléfono sin red.
- Que un cuidador se entere cuando falta una confirmación.

**Non-Goals:**

- Recomendar dosis, detectar interacciones o interpretar resultados.
- Reservar horas en sistemas de centros de salud.
- Reemplazar un dispositivo de alerta médica o los servicios de urgencia.

## Decisions

### D1. Avisos en tres capas

| Capa | Funciona sin servidor | Uso |
| --- | --- | --- |
| Alarma local (`AlarmManager`) | Sí | Tomas y recordatorios ya sincronizados |
| Push FCM con texto genérico | No | Cambios hechos por otro familiar y escalamiento |
| Sincronización periódica (`WorkManager`, 15 min o más) | No | Respaldo si FCM no llega o el teléfono no tiene servicios de Google |

El servidor solo necesita salida a internet para FCM, por lo que CGNAT no afecta. El mensaje contiene únicamente un identificador opaco y un texto como "Hay un aviso familiar". La app obtiene el detalle desde el servidor por Tailscale.

Alternativa: ntfy autoalojado evita a Google, pero exige una conexión permanente por la VPN y gasta más batería. El envío queda detrás de una interfaz para poder cambiarlo.

### D2. Escalamiento en el servidor

El worker busca tomas críticas sin confirmación después del plazo y crea avisos en una tabla `notification_outbox`, con clave única por toma y destinatario para no duplicar.

El servidor no distingue entre "no tomó" y "tomó, pero el teléfono está sin red". Por eso el texto siempre dice **"sin confirmación"**, nunca "no tomó el medicamento".

### D3. Horarios como reglas locales

Un tratamiento guarda horas locales, días o intervalo, inicio y término. Las tomas concretas se generan con 14 días de anticipación, tanto en el servidor como en el teléfono, con un identificador determinista (`medicamento + fecha + hora`). Así una confirmación sin conexión coincide con la toma del servidor.

Los tratamientos por intervalo ("cada 8 horas") se calculan sobre tiempo transcurrido y no sobre hora local.

### D4. Sincronización con versión por registro

- Cada registro tiene `version` y `updated_at`; el teléfono pide los cambios desde su último cursor.
- Las escrituras sin conexión van a una cola local con clave de idempotencia.
- Las confirmaciones de toma solo se agregan, por lo que no generan conflictos.
- Si dos personas editan el mismo registro, el segundo recibe un conflicto y elige qué conservar. En dosis y horarios nunca se combina automáticamente.

### D5. Stock calculado por movimientos

El stock es la suma de movimientos (retiro, compra, toma, ajuste, pérdida), no un número editable. Los días restantes se calculan con el horario vigente. Para medicamentos "según necesidad" se muestra solo la cantidad.

### D6. Modelo de datos

| Tabla | Campos principales |
| --- | --- |
| `care_event` | tipo, estado, especialidad, centro, fecha, profesional, acompañante, preparación, `series_id` |
| `therapy_series` | tipo, sesiones indicadas, sesiones realizadas |
| `medication` | nombre, principio activo, presentación, dosis indicada, crítica, indicaciones, inicio, término |
| `dose` | identificador determinista, hora prevista, estado, confirmada por, hora |
| `stock_movement` | medicamento, tipo, cantidad, fecha |
| `prescription` | emisión, vencimiento, centro, tipo, documento |
| `pickup` | receta, fecha, ventana, encargado, estado, cantidades recibidas y pendientes |
| `notification_outbox` | destinatario, tipo, clave única, estado, intentos |

## Risks / Trade-offs

- [Algunos fabricantes detienen apps en segundo plano] → Asistente que guía a excluir la app del ahorro de batería y una alarma de prueba en la instalación.
- [Falsa tranquilidad: "si no avisó, todo está bien"] → La app muestra la última sincronización de cada integrante y avisa si pasa 24 horas sin contacto.
- [Demasiados avisos hacen que se ignoren] → Agrupación, horario de silencio y escalamiento solo para medicamentos marcados como críticos.
- [Error al transcribir una dosis] → Confirmación con resumen, foto de la receta e historial de cambios.
- [Doble toma cuando dos personas ayudan] → La toma muestra quién la confirmó y advierte antes de una segunda confirmación.

## Migration Plan

1. Activar primero la agenda y luego los medicamentos.
2. Usar en paralelo con el método actual (pastillero, calendario) durante 30 días.
3. Activar el escalamiento cuando las confirmaciones sean estables.

Reversa: desactivar el worker de avisos. Las alarmas locales ya programadas siguen funcionando.
