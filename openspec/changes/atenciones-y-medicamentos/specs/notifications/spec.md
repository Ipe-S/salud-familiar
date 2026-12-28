# Spec Delta

## Purpose

Informa a la persona correcta en el momento oportuno y avisa a los cuidadores cuando algo importante queda sin confirmar, sin exponer datos de salud.

## ADDED Requirements

### Requirement: Recordatorios de atenciones

El sistema SHALL recordar cada atención 7 días, 1 día y 3 horas antes, y SHALL permitir cambiar esos plazos por atención.

#### Scenario: Hora agendada

- **WHEN** falta 1 día para una atención
- **THEN** el integrante con cuenta y el acompañante reciben hora, lugar y preparación

### Requirement: Alarma local de medicamentos

La app SHALL activar las alarmas de toma ya sincronizadas aunque no haya internet, servidor o red privada, y SHALL reprogramarlas al reiniciar el teléfono.

#### Scenario: Teléfono sin red

- **WHEN** llega la hora de una toma y el teléfono está en modo avión
- **THEN** la alarma suena a la hora prevista

#### Scenario: Reinicio

- **WHEN** el teléfono se reinicia y el usuario lo desbloquea
- **THEN** las alarmas futuras quedan programadas sin abrir la app

### Requirement: Escalamiento a cuidadores

El sistema SHALL avisar al cuidador principal si una toma marcada como crítica no tiene confirmación después de 30 minutos, y al siguiente cuidador después de 60 minutos. Los plazos SHALL ser configurables.

#### Scenario: Toma crítica sin confirmar

- **WHEN** pasan 30 minutos sin confirmación recibida en el servidor
- **THEN** el cuidador principal recibe un aviso que dice "sin confirmación" y no afirma que la toma se omitió

#### Scenario: Confirmación tardía

- **WHEN** la confirmación llega después del aviso
- **THEN** los cuidadores avisados reciben la actualización y se detiene el escalamiento

### Requirement: Privacidad del aviso

Los mensajes enviados por servicios externos MUST NOT contener nombres, diagnósticos, medicamentos, centros ni otros datos de salud. La pantalla bloqueada SHALL mostrar un texto genérico, salvo que el usuario lo cambie.

#### Scenario: Aviso con la red privada apagada

- **WHEN** un cuidador recibe un aviso y su teléfono no puede contactar el servidor
- **THEN** ve "Hay un aviso familiar" y la indicación de conectarse a la red privada para ver el detalle

### Requirement: Preferencias de aviso

El sistema SHALL permitir configurar por usuario tipos de aviso y horario de silencio. Las tomas y los escalamientos críticos SHALL sonar durante el silencio, salvo que el usuario lo desactive expresamente.

#### Scenario: Horario de silencio

- **WHEN** ocurre un aviso de stock bajo durante el horario de silencio
- **THEN** el aviso se entrega al terminar ese horario

### Requirement: Estado de los avisos

La app SHALL verificar los permisos de notificación, alarmas exactas y ahorro de batería, y SHALL advertir si alguno impide avisar. Los cuidadores SHALL ver la última sincronización de cada integrante.

#### Scenario: Permiso retirado

- **WHEN** el usuario desactiva el permiso de notificaciones
- **THEN** la app muestra una advertencia permanente con acceso directo para corregirlo

#### Scenario: Teléfono sin contacto

- **WHEN** el teléfono de un integrante con medicamentos críticos no se sincroniza en 24 horas
- **THEN** el cuidador principal recibe un aviso
