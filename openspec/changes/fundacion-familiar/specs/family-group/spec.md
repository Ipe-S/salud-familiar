# Spec Delta

## Purpose

Define el grupo familiar y sus integrantes, incluidos los que no usan la aplicación, como base para organizar toda la información de salud.

## ADDED Requirements

### Requirement: Registro de integrantes

El sistema SHALL permitir que un administrador familiar registre integrantes con nombre, fecha de nacimiento y parentesco. El RUN, la previsión y el centro de salud SHALL ser opcionales.

#### Scenario: Integrante sin cuenta

- **WHEN** un administrador registra a una abuela sin crearle cuenta
- **THEN** la abuela aparece como integrante gestionado y se le pueden asignar cuidadores

#### Scenario: RUN inválido

- **WHEN** se ingresa un RUN cuyo dígito verificador no corresponde
- **THEN** el sistema rechaza el valor e indica que el RUN no es válido

### Requirement: Datos previsionales chilenos

El sistema SHALL permitir registrar la previsión como Fonasa (tramo A, B, C o D), Isapre (nombre y plan), Fuerzas Armadas y de Orden, particular u otra, además de seguros complementarios.

#### Scenario: Cambio de previsión

- **WHEN** un cuidador cambia la previsión de Fonasa a Isapre
- **THEN** el sistema guarda la nueva previsión con su fecha de inicio y conserva la anterior en el historial

### Requirement: Centros de salud frecuentes

El sistema SHALL permitir asociar a cada integrante uno o más centros de salud, con tipo (CESFAM, CECOSF, posta, SAPU o SAR, COSAM, hospital, CRS o CDT, clínica, centro privado, laboratorio o farmacia), dirección y teléfono.

#### Scenario: Reutilizar un centro

- **WHEN** dos integrantes se atienden en el mismo CESFAM
- **THEN** ambos usan el mismo registro del centro y un cambio de teléfono se refleja en los dos

### Requirement: Invitación al grupo

El sistema SHALL permitir que un administrador invite a un familiar mediante un código de un solo uso que vence a las 48 horas.

#### Scenario: Invitación válida

- **WHEN** un familiar usa un código vigente
- **THEN** crea su cuenta y queda vinculado al integrante indicado en la invitación

#### Scenario: Invitación vencida o usada

- **WHEN** se usa un código vencido o ya utilizado
- **THEN** el sistema rechaza el registro sin revelar datos de la familia

### Requirement: Baja de un integrante

El sistema SHALL permitir archivar a un integrante, lo que detiene sus recordatorios y conserva su historial. La eliminación definitiva SHALL requerir una confirmación separada de un administrador.

#### Scenario: Archivar integrante

- **WHEN** un administrador archiva a un integrante
- **THEN** se cancelan todos sus recordatorios futuros en todos los dispositivos

#### Scenario: Eliminación definitiva

- **WHEN** un administrador confirma la eliminación definitiva
- **THEN** los datos y documentos dejan de estar disponibles y el sistema informa que los respaldos anteriores los conservan hasta su vencimiento
