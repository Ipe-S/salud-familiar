# Spec Delta

## Purpose

Permite que cada familiar ingrese de forma segura desde sus dispositivos y que un teléfono perdido se pueda desvincular de inmediato.

## ADDED Requirements

### Requirement: Inicio de sesión

El sistema SHALL autenticar cada cuenta con usuario y contraseña de al menos 12 caracteres, y SHALL limitar los intentos fallidos.

#### Scenario: Credenciales correctas

- **WHEN** un familiar ingresa credenciales válidas
- **THEN** obtiene una sesión asociada a ese dispositivo

#### Scenario: Intentos repetidos

- **WHEN** ocurren 5 intentos fallidos seguidos para una cuenta
- **THEN** el sistema bloquea nuevos intentos durante 15 minutos y responde sin indicar si la cuenta existe

### Requirement: Sesión persistente por dispositivo

La sesión SHALL mantenerse activa sin pedir la contraseña mientras el dispositivo se use al menos una vez cada 60 días.

#### Scenario: Uso habitual

- **WHEN** un abuelo abre la app una semana después de su último uso
- **THEN** accede sin escribir su contraseña, después del bloqueo de pantalla de la app

### Requirement: Bloqueo de la aplicación

La app SHALL pedir biometría o el PIN del teléfono al abrirse y después de 5 minutos en segundo plano. Las alarmas de medicamentos SHALL poder atenderse sin ese desbloqueo.

#### Scenario: Confirmar una toma con la app bloqueada

- **WHEN** suena una alarma y la app está bloqueada
- **THEN** el usuario puede confirmar o posponer la toma sin ver el resto de la información

### Requirement: Dispositivos vinculados

El sistema SHALL mostrar a cada usuario sus dispositivos y permitirle cerrar la sesión de cualquiera de ellos.

#### Scenario: Teléfono perdido

- **WHEN** un usuario revoca un dispositivo
- **THEN** ese dispositivo no puede consultar el servidor y borra sus datos locales en su siguiente conexión

### Requirement: Recuperación de acceso

El sistema SHALL permitir que un administrador genere un código de recuperación de un solo uso con vigencia de 1 hora para otra cuenta.

#### Scenario: Recuperación de contraseña

- **WHEN** un familiar usa un código de recuperación vigente
- **THEN** define una contraseña nueva y se cierran sus demás sesiones
