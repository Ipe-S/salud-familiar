# Spec Delta

## Purpose

Mantiene la lista vigente de medicamentos de cada integrante, sus horarios, tomas y stock, según lo indicado por el profesional de salud.

## ADDED Requirements

### Requirement: Registro de tratamiento

El sistema SHALL registrar nombre, principio activo, presentación, dosis indicada, horario, vía, inicio, término e indicaciones, y SHALL mostrar un resumen para confirmar antes de guardar.

#### Scenario: Confirmación del resumen

- **WHEN** un cuidador completa un tratamiento
- **THEN** el sistema muestra dosis y horarios en lenguaje simple y guarda solo después de la confirmación

### Requirement: Horarios de toma

El sistema SHALL admitir horas fijas, intervalo en horas, días de la semana, tratamientos por ciclos y uso según necesidad.

#### Scenario: Cambio de hora oficial

- **WHEN** Chile cambia de horario y existe una toma diaria a las 08:00
- **THEN** la toma sigue programada a las 08:00 de la hora local

#### Scenario: Uso según necesidad

- **WHEN** un medicamento es "según necesidad"
- **THEN** no genera alarmas y permite registrar cada uso con su hora

### Requirement: Confirmación de tomas

El sistema SHALL permitir marcar cada toma como tomada, pospuesta u omitida, con quién la registró y cuándo.

#### Scenario: Toma ya confirmada

- **WHEN** un segundo cuidador intenta confirmar una toma ya registrada
- **THEN** el sistema muestra quién la confirmó y a qué hora, y no descuenta stock otra vez

### Requirement: Cambio y suspensión

El sistema SHALL conservar las versiones anteriores de un tratamiento al cambiar su dosis, horario o estado.

#### Scenario: Suspensión

- **WHEN** un cuidador suspende un medicamento
- **THEN** se cancelan sus alarmas futuras en todos los dispositivos y queda en el historial con fecha y motivo

### Requirement: Stock en casa

El sistema SHALL calcular el stock y los días restantes según el horario vigente, y SHALL avisar cuando queden 7 días o el plazo que defina el cuidador.

#### Scenario: Stock bajo

- **WHEN** quedan 7 días de un medicamento permanente y no hay un retiro programado
- **THEN** los cuidadores reciben un aviso de stock bajo

### Requirement: Sin recomendaciones clínicas

El sistema MUST NOT sugerir dosis, sustituciones, qué hacer ante una toma olvidada ni interpretar síntomas. En esos casos SHALL indicar que se consulte al profesional tratante o al químico farmacéutico.

#### Scenario: Toma olvidada

- **WHEN** un usuario marca una toma como omitida
- **THEN** la app registra la omisión y muestra las indicaciones guardadas de la receta junto con la recomendación de consultar, sin proponer una dosis
