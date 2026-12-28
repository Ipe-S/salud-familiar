# Spec Delta

## Purpose

Garantiza que la información de salud pueda recuperarse ante la falla, pérdida o robo del servidor, sin quedar expuesta en los respaldos.

## ADDED Requirements

### Requirement: Respaldo diario cifrado

El sistema SHALL generar cada día un respaldo cifrado de la base de datos y los documentos en un medio distinto del disco principal, y SHALL conservar 7 copias diarias, 4 semanales y 12 mensuales.

#### Scenario: Respaldo exitoso

- **WHEN** termina el respaldo diario
- **THEN** queda registrada la fecha, el tamaño y el resultado de la verificación de integridad

### Requirement: Copia fuera de casa

El sistema SHALL mantener al menos una copia cifrada fuera del domicilio, con antigüedad máxima de 7 días.

#### Scenario: Copia externa atrasada

- **WHEN** pasan más de 7 días sin una copia externa correcta
- **THEN** el sistema avisa a los administradores

### Requirement: Aviso de falla

El sistema SHALL avisar a los administradores cuando un respaldo falle o no se ejecute en 36 horas.

#### Scenario: Disco de respaldo desconectado

- **WHEN** el respaldo no puede escribir en su destino
- **THEN** los administradores reciben un aviso el mismo día

### Requirement: Restauración comprobable

El sistema SHALL incluir un procedimiento documentado que restaure el servicio completo en un equipo limpio en menos de 2 horas.

#### Scenario: Simulacro de restauración

- **WHEN** un administrador sigue el procedimiento en un equipo limpio
- **THEN** el servicio inicia y la cantidad de integrantes, registros y documentos coincide con el respaldo
