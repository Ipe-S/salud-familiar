# Design

## Context

Motivación en `proposal.md`. Este documento fija la arquitectura base que heredan los demás cambios.

Restricciones:

- Un solo servidor Debian 13 en casa, con Docker, detrás de una conexión que puede tener CGNAT.
- Uso personal, 5 a 12 integrantes, una sola persona manteniendo el sistema.
- Costo de software y servicios igual a cero.
- Datos de salud: son los más sensibles que tendrá el servidor.
- El servidor puede estar apagado o sin internet; la aplicación debe seguir siendo útil.

## Goals / Non-Goals

**Goals:**

- Arquitectura que una persona pueda operar, actualizar y restaurar.
- Ningún puerto abierto a internet.
- Recordatorios que funcionen aunque el servidor no responda.

**Non-Goals:**

- Alta disponibilidad, Kubernetes o microservicios.
- Versión para iPhone o web en esta etapa.
- Integración automática con Fonasa, Isapres, ClaveÚnica o fichas clínicas.
- Uso por clínicas o por familias distintas en el mismo servidor.

## Architecture

```mermaid
flowchart LR
  subgraph Telefonos["Teléfonos de la familia"]
    APP["App Android<br/>Kotlin + Compose"]
    ROOM[("Base local cifrada")]
    ALARM["Alarmas locales"]
    APP --- ROOM
    APP --- ALARM
  end
  subgraph Homelab["Servidor Debian 13 (Docker Compose)"]
    TS["tailscale serve<br/>HTTPS"]
    API["API FastAPI"]
    WORKER["Worker<br/>avisos y tareas"]
    PG[("PostgreSQL")]
    DOCS[("Documentos cifrados")]
    BK["restic"]
  end
  FCM["Firebase Cloud Messaging<br/>solo 'hay novedades'"]
  OFF[("Respaldo externo cifrado")]
  APP -- "red privada Tailscale" --> TS --> API
  API --> PG
  API --> DOCS
  WORKER --> PG
  WORKER -- "sin datos de salud" --> FCM --> APP
  PG --> BK
  DOCS --> BK
  BK --> OFF
```

| Componente | Tecnología | Licencia o costo |
| --- | --- | --- |
| Aplicación | Kotlin, Jetpack Compose, Room, WorkManager, AlarmManager | Gratis, código abierto |
| API | Python, FastAPI, SQLAlchemy, Alembic | Gratis, código abierto |
| Worker | Misma imagen que la API, otro comando | Gratis |
| Base de datos | PostgreSQL | Gratis, código abierto |
| Acceso remoto y HTTPS | Tailscale Personal + `tailscale serve` | Gratis para uso no comercial, 6 usuarios |
| Aviso push | Firebase Cloud Messaging | Gratis |
| Respaldo | restic | Gratis, código abierto |

## Decisions

### D1. Monolito modular en vez de microservicios

Una API con módulos (`familia`, `atenciones`, `medicamentos`, `avisos`, `documentos`, `ges`) y un worker que usa la misma imagen. Son tres contenedores: `api`, `worker` y `db`.

Alternativas: microservicios (demasiada operación para una persona); PocketBase (un solo binario, muy rápido de partir, pero los permisos por integrante, la sincronización y el escalamiento de avisos quedarían en scripts difíciles de probar).

### D2. FastAPI + PostgreSQL

FastAPI genera el contrato OpenAPI, del que se deriva el cliente Android. PostgreSQL entrega transacciones, restricciones y una cola de trabajos con `FOR UPDATE SKIP LOCKED`, lo que evita agregar Redis.

Alternativas: SQLite (simple, pero la API y el worker escriben a la vez); SQL Server (la edición gratuita tiene límites y consume más memoria).

### D3. Android nativo en Kotlin

Lo crítico es la fiabilidad de las alarmas, el reinicio del teléfono y el ahorro de batería. Eso se controla mejor con las API nativas.

Alternativa: Flutter, razonable si más adelante se quiere iPhone. Se descarta porque las alarmas requerirían código nativo de todos modos.

### D4. Tailscale en vez de exponer el servidor

La API escucha solo en `127.0.0.1:8090` y `tailscale serve` la publica con certificado HTTPS en el puerto 8443 del tailnet. Funciona con CGNAT y no abre puertos.

- La política de acceso permite a la familia **solo** el puerto 8443 del servidor; nunca SSH, Cockpit, Portainer ni la red local.
- El plan gratuito permite 6 usuarios y dispositivos ilimitados. Un abuelo sin celular es un integrante gestionado y no ocupa cupo. Si faltan cupos, se evalúa compartir el nodo o Headscale.
- El nombre del equipo queda en registros públicos de certificados: usar un nombre neutro, sin "salud" ni apellidos.

Alternativas: Cloudflare Tunnel (gratis, pero descifra el tráfico en un tercero y deja el inicio de sesión público); WireGuard directo (requiere IP alcanzable).

### D5. Autenticación propia, sin correo ni terceros

Usuario y contraseña con Argon2id, token de acceso de 15 minutos y token de renovación rotatorio por dispositivo. En Android se guardan protegidos por Android Keystore. La recuperación la hace un administrador de la familia con un código de un solo uso; si no hay administrador disponible, se usa un comando en el servidor.

### D6. Autorización centralizada por integrante

Todo dato de salud lleva `member_id`. Una única función `authorize(cuenta, integrante, acción, privacidad)` decide el acceso y ningún endpoint consulta datos sin pasar por ella. Una prueba automática recorre todas las rutas y falla si alguna no la aplica.

Modelo base:

| Tabla | Campos principales |
| --- | --- |
| `member` | nombre, fecha de nacimiento, RUN opcional, previsión, tramo o plan, centro de salud, zona horaria |
| `account` | usuario, hash, `member_id`, administrador, estado |
| `grant` | `account_id`, `member_id`, nivel (`ver`, `gestionar`) |
| `device` | `account_id`, nombre, token de push, último uso, revocado |
| `audit_event` | cuenta, integrante, acción, recurso, fecha |

### D7. Cifrado

- En tránsito: HTTPS dentro de Tailscale.
- Documentos: AES-256-GCM por archivo, con la clave en un secreto de Docker fuera del volumen de datos.
- Base de datos: el volumen se aloja en una partición LUKS. Si el disco actual no está cifrado, se migra antes de cargar datos reales.
- Respaldos: restic cifra siempre. Su contraseña y la clave de documentos se guardan también fuera del servidor; sin ellas no hay recuperación.

### D8. Horas y zonas horarias

Los instantes se guardan en UTC junto con la zona IANA del lugar (`America/Santiago`, `America/Punta_Arenas`, `America/Coyhaique`, `Pacific/Easter`). Las tomas recurrentes se guardan como hora local, para que las 08:00 sigan siendo las 08:00 después de un cambio de hora.

## Risks / Trade-offs

- [El servidor es un punto único de falla] → Copia local en cada teléfono, alarmas locales y respaldo externo.
- [RAID se confunde con respaldo] → El espejo no protege de borrados ni de robo; restic guarda una copia fuera de casa.
- [El mismo servidor aloja juegos y otros servicios] → Stack y red Docker propios, contenedores sin root y sin acceso al socket de Docker.
- [Un familiar apaga Tailscale] → El aviso push llega igual por FCM, sin detalle, y la app muestra que está desconectada.
- [Solo una persona sabe operar el sistema] → Guía de restauración impresa y un segundo administrador familiar.
- [Android exigirá desarrolladores verificados a nivel global en 2027] → Usar cuenta de distribución limitada y registrar la app antes de repartir el APK.

## Migration Plan

1. Desplegar con datos ficticios y probar desde dos teléfonos.
2. Ejecutar una restauración completa en otra carpeta o equipo.
3. Cargar un solo integrante real durante dos semanas.
4. Incorporar al resto de la familia.

Reversa: `docker compose down`, volver a la etiqueta de imagen anterior y restaurar el respaldo previo a la migración.
