# Proposal

## Why

La información de salud de la familia (padres, hijos, abuelos y abuelas) está repartida entre papeles, chats y la memoria de cada uno. Antes de registrar horas o medicamentos se necesita una base segura: quién pertenece a la familia, quién puede ver o gestionar a quién, y cómo se protegen y recuperan los datos.

## What Changes

- Servidor autoalojado en el homelab, accesible solo desde la red privada de la familia.
- Grupo familiar con integrantes que tienen cuenta propia o son gestionados por otra persona (niños, abuelos sin celular).
- Permisos por integrante: quién ve y quién gestiona la información de cada uno.
- Inicio de sesión por dispositivo, con bloqueo biométrico en Android.
- Registro de accesos y cambios.
- Respaldos cifrados con restauración comprobada.

## Capabilities

### New Capabilities

- `family-group`: grupo familiar, integrantes, datos de salud previsional e invitaciones.
- `access-control`: roles y permisos de cada cuenta sobre cada integrante.
- `user-auth`: cuentas, sesiones por dispositivo y bloqueo de la aplicación.
- `audit-log`: historial de accesos y modificaciones a datos de salud.
- `backup-recovery`: respaldo cifrado, restauración y aviso de fallas.

### Modified Capabilities

Ninguna.

## Impact

- Repositorio nuevo: `server/` (API y worker), `android/` (aplicación) y `deploy/` (Docker Compose).
- Servidor Debian 13 con Docker: nuevo stack independiente en `/mnt/datos/salud-familiar`.
- Tailscale: nueva regla de acceso para los teléfonos de la familia.
