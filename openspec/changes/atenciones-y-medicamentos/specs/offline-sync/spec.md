# Spec Delta

## Purpose

Permite consultar y registrar información cuando no hay internet o el servidor de la casa está apagado, sin perder ni duplicar datos.

## ADDED Requirements

### Requirement: Consulta sin conexión

La app SHALL mostrar sin conexión la agenda de los próximos 90 días, los medicamentos vigentes, los retiros y los contactos de los integrantes accesibles, con la fecha de la última sincronización.

#### Scenario: Servidor apagado

- **WHEN** el usuario abre la app y el servidor no responde
- **THEN** ve los últimos datos sincronizados y un indicador con su fecha

### Requirement: Registro sin conexión

La app SHALL permitir confirmar tomas, registrar retiros y crear o editar atenciones sin conexión, y SHALL enviarlos al recuperar la conexión.

#### Scenario: Envío repetido

- **WHEN** una confirmación se envía dos veces por una conexión inestable
- **THEN** el servidor guarda una sola confirmación y descuenta el stock una sola vez

### Requirement: Conflictos de edición

El sistema SHALL detectar cuando dos personas cambian el mismo registro y MUST NOT sobrescribir en silencio dosis, horarios ni fechas de atención.

#### Scenario: Dos cambios de horario

- **WHEN** un cambio hecho sin conexión choca con otro ya guardado
- **THEN** el usuario ve ambas versiones, con autor y hora, y elige cuál conservar

### Requirement: Protección de la copia local

La copia local SHALL estar cifrada y SHALL borrarse al cerrar sesión, revocar el dispositivo o perder el permiso sobre un integrante.

#### Scenario: Cierre de sesión con cambios pendientes

- **WHEN** el usuario cierra sesión con registros sin enviar
- **THEN** la app advierte que se perderán y ofrece sincronizar antes
