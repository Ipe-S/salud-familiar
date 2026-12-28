# Spec Delta

## Purpose

Ayuda a la familia a seguir los casos GES y sus plazos, usando los datos entregados por el centro o asegurador y las fuentes oficiales.

## ADDED Requirements

### Requirement: Registro de casos GES

El sistema SHALL registrar por integrante el problema de salud GES, etapa (sospecha, confirmación, tratamiento o seguimiento), asegurador, prestador, fecha de inicio y constancia de información.

#### Scenario: Caso nuevo

- **WHEN** un cuidador registra un caso y adjunta la constancia
- **THEN** el caso aparece en la ficha con su etapa y el documento vinculado

#### Scenario: Caso sin constancia

- **WHEN** un caso no tiene constancia adjunta
- **THEN** el sistema lo muestra como dato pendiente

### Requirement: Plazos con origen

El sistema SHALL permitir ingresar la fecha límite de cada prestación garantizada junto con el origen del dato, y MUST NOT calcular ni suponer plazos.

#### Scenario: Plazo próximo

- **WHEN** faltan 10 días para la fecha límite y la prestación no está realizada
- **THEN** los cuidadores reciben un aviso

#### Scenario: Plazo cumplido sin atención

- **WHEN** se cumple la fecha límite sin atención registrada
- **THEN** el sistema muestra los canales del asegurador y de la Superintendencia de Salud para que la familia verifique y reclame

### Requirement: Catálogo oficial versionado

El sistema SHALL mantener el catálogo de problemas GES con número, nombre, decreto, fecha de vigencia y enlace oficial, y SHALL permitir actualizarlo sin reinstalar la app.

#### Scenario: Nuevo decreto

- **WHEN** un administrador carga una nueva versión del catálogo
- **THEN** los casos nuevos la usan y los existentes conservan la versión con que se registraron

### Requirement: Información orientativa

El sistema SHALL indicar en cada caso que la información es orientativa y que el asegurador o la Superintendencia de Salud confirma los derechos.

#### Scenario: Consulta del caso

- **WHEN** el usuario abre un caso GES
- **THEN** ve la advertencia y el enlace a la ficha oficial del problema de salud
