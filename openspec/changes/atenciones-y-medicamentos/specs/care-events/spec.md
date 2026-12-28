# Spec Delta

## Purpose

Organiza las atenciones de salud de cada integrante, desde que se indican hasta que se obtiene su resultado, para que ninguna quede olvidada.

## ADDED Requirements

### Requirement: Tipos de atención

El sistema SHALL permitir registrar controles, consultas, sesiones de terapia, exámenes, procedimientos, atenciones dentales, vacunas y urgencias, con integrante, fecha, centro, especialidad y modalidad presencial o telemedicina.

#### Scenario: Registrar un control

- **WHEN** un cuidador registra un control para un integrante con fecha, hora y centro
- **THEN** el control aparece en la agenda de quienes tienen acceso a ese integrante

### Requirement: Ciclo de vida de la atención

El sistema SHALL manejar los estados por agendar, en lista de espera, agendada, confirmada, realizada, inasistencia, cancelada y reprogramada, y SHALL conservar el historial de cambios.

#### Scenario: Interconsulta en espera

- **WHEN** se registra una interconsulta sin fecha asignada
- **THEN** queda en lista de espera con su fecha de emisión y muestra los días transcurridos

#### Scenario: Reprogramación

- **WHEN** el centro cambia la fecha de una hora
- **THEN** la nueva fecha reemplaza los recordatorios anteriores y la fecha original queda en el historial

### Requirement: Preparación de exámenes y procedimientos

El sistema SHALL permitir registrar indicaciones de preparación con su anticipación y los documentos o elementos que se deben llevar.

#### Scenario: Examen con ayuno

- **WHEN** un examen agendado para las 08:30 tiene la indicación "ayuno desde las 22:00"
- **THEN** el integrante y su acompañante reciben el recordatorio antes de las 22:00 del día anterior

### Requirement: Acompañante y traslado

El sistema SHALL permitir asignar un acompañante a una atención y SHALL mostrar las que requieren acompañante y no lo tienen.

#### Scenario: Procedimiento sin acompañante

- **WHEN** faltan 3 días para un procedimiento que requiere acompañante y nadie está asignado
- **THEN** los cuidadores del integrante reciben un aviso

#### Scenario: Acompañante acepta

- **WHEN** un familiar acepta acompañar
- **THEN** la atención muestra su nombre y se cierra el aviso para los demás

### Requirement: Series de terapia

El sistema SHALL agrupar sesiones de kinesiología, fonoaudiología, terapia ocupacional, psicología u otras en una serie con el número de sesiones indicadas.

#### Scenario: Avance de la serie

- **WHEN** se marca como realizada la sesión 4 de 10
- **THEN** la serie muestra 4 realizadas y 6 pendientes

#### Scenario: Inasistencia

- **WHEN** una sesión queda como inasistencia
- **THEN** no se cuenta como realizada y se ofrece registrar una nueva fecha

### Requirement: Resultados y próximos pasos

El sistema SHALL permitir registrar, al cerrar una atención, notas, resultados pendientes con fecha estimada y la fecha sugerida del próximo control.

#### Scenario: Resultado pendiente

- **WHEN** llega la fecha estimada de un resultado que no se ha marcado como recibido
- **THEN** el cuidador recibe un recordatorio para retirarlo o descargarlo

#### Scenario: Próximo control

- **WHEN** se indica un control en 3 meses
- **THEN** se crea una atención "por agendar" y se avisa con 30 días de anticipación

### Requirement: Agenda familiar

El sistema SHALL mostrar una agenda combinada de los integrantes accesibles, con filtro por integrante y tipo, y SHALL advertir cuando un acompañante tenga dos atenciones a la misma hora.

#### Scenario: Choque de horario

- **WHEN** se asigna a un familiar que ya acompaña otra atención en ese horario
- **THEN** el sistema advierte el choque y permite continuar o elegir a otra persona
