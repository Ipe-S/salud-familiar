# Spec Delta

## Purpose

Deja constancia de quién consultó o cambió información de salud, para dar confianza a la familia y poder corregir errores.

## ADDED Requirements

### Requirement: Registro de cambios

El sistema SHALL registrar cada creación, modificación y eliminación de datos de salud con cuenta, integrante, fecha y valores anterior y nuevo.

#### Scenario: Cambio de dosis

- **WHEN** un cuidador cambia la dosis de un medicamento
- **THEN** el historial muestra quién hizo el cambio, cuándo, la dosis anterior y la nueva

### Requirement: Registro de accesos

El sistema SHALL registrar la apertura de fichas, documentos y enlaces compartidos.

#### Scenario: Consulta de un documento

- **WHEN** un familiar abre el resultado de un examen de otro integrante
- **THEN** el titular puede ver qué cuenta lo abrió y cuándo

### Requirement: Historial protegido

El historial SHALL conservarse al menos 2 años y MUST NOT poder modificarse desde la aplicación.

#### Scenario: Intento de borrado

- **WHEN** un administrador intenta borrar un evento del historial desde la app
- **THEN** el sistema no ofrece ni acepta esa operación

### Requirement: Registros técnicos sin datos de salud

Los registros técnicos del servidor MUST NOT contener nombres, RUN, diagnósticos, medicamentos, contraseñas ni contenido de documentos.

#### Scenario: Error al guardar un medicamento

- **WHEN** una operación falla y genera un registro técnico
- **THEN** el registro contiene identificadores internos y el tipo de error, sin datos del integrante
