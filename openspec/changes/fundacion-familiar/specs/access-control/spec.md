# Spec Delta

## Purpose

Controla qué puede ver y gestionar cada familiar sobre cada integrante, para compartir lo necesario sin exponer toda la información de salud.

## ADDED Requirements

### Requirement: Permisos por integrante

El sistema SHALL otorgar acceso por cada par de cuenta e integrante, con nivel "ver" o "gestionar". Sin un permiso explícito, el acceso SHALL ser denegado.

#### Scenario: Cuidador con permiso de gestión

- **WHEN** una hija con permiso "gestionar" sobre su madre registra una hora médica
- **THEN** el sistema guarda la hora

#### Scenario: Permiso solo de lectura

- **WHEN** un familiar con permiso "ver" intenta modificar un medicamento
- **THEN** el sistema rechaza el cambio y conserva el dato original

#### Scenario: Sin permiso

- **WHEN** una cuenta sin permiso solicita datos de un integrante por su identificador
- **THEN** el sistema responde como si el registro no existiera

### Requirement: Control del titular

Un integrante adulto con cuenta SHALL gestionar su propia información y SHALL poder otorgar o revocar permisos sobre ella.

#### Scenario: Revocación por el titular

- **WHEN** un abuelo revoca el acceso de un familiar
- **THEN** ese familiar pierde el acceso en la siguiente solicitud y la app borra la copia local en la siguiente sincronización

### Requirement: Administrador sin acceso clínico automático

El rol de administrador familiar SHALL permitir gestionar integrantes e invitaciones, y MUST NOT otorgar por sí solo acceso a la información de salud de adultos con cuenta propia.

#### Scenario: Administrador sin permiso clínico

- **WHEN** un administrador sin permiso sobre un adulto abre su ficha
- **THEN** ve solo nombre y parentesco

### Requirement: Registros privados

El sistema SHALL permitir que un titular marque un registro como privado, visible solo para él y para las cuentas que elija.

#### Scenario: Registro privado en agenda compartida

- **WHEN** un cuidador sin acceso al registro privado consulta la agenda familiar
- **THEN** el registro no aparece ni se menciona su existencia

### Requirement: Integrantes menores de edad

El sistema SHALL exigir al menos un adulto con permiso "gestionar" por cada integrante menor de 18 años, y SHALL avisar al cumplir 18 para revisar los permisos.

#### Scenario: Último responsable

- **WHEN** se intenta quitar el permiso del único adulto responsable de un menor
- **THEN** el sistema rechaza el cambio hasta que se asigne otro adulto

#### Scenario: Mayoría de edad

- **WHEN** un integrante cumple 18 años
- **THEN** el sistema avisa a él, si tiene cuenta, y a sus responsables que deben revisar los permisos
