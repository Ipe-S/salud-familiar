# Spec Delta

## Purpose

Permite entregar a un profesional solo la información necesaria y asegura que la familia pueda llevarse sus datos cuando quiera.

## ADDED Requirements

### Requirement: Resumen para una consulta

El sistema SHALL generar un PDF de un integrante con las secciones que el usuario elija entre antecedentes, medicamentos vigentes, adherencia, atenciones recientes y preguntas para el profesional.

#### Scenario: Selección de secciones

- **WHEN** el usuario elige solo medicamentos y preguntas
- **THEN** el PDF contiene solo esas secciones, la fecha de generación y la aclaración de que son datos registrados por la familia

#### Scenario: Registro privado

- **WHEN** existe un registro privado que el usuario no puede ver
- **THEN** el PDF no lo incluye ni lo menciona

### Requirement: Registro de lo compartido

El sistema SHALL registrar quién generó cada resumen, cuándo y con qué secciones.

#### Scenario: Consulta del titular

- **WHEN** el titular revisa su historial
- **THEN** ve los resúmenes generados y sus secciones

### Requirement: Exportación completa

El sistema SHALL permitir que el titular o su responsable exporte todos los datos de un integrante en formato abierto, con documentos originales, protegido con contraseña.

#### Scenario: Exportar un integrante

- **WHEN** un titular solicita la exportación e ingresa una contraseña
- **THEN** recibe un archivo cifrado con sus datos en JSON y CSV y sus documentos

### Requirement: Exportación al calendario

El sistema SHALL permitir agregar una atención al calendario del teléfono con un título genérico inicial y SHALL advertir que ese calendario puede sincronizarse con terceros.

#### Scenario: Agregar al calendario

- **WHEN** el usuario agrega un control al calendario
- **THEN** el evento se propone con el título "Compromiso familiar" y puede editarlo antes de guardar
