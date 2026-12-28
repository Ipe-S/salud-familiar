# Spec Delta

## Purpose

Reúne los documentos de salud de cada integrante en un solo lugar cifrado, para encontrarlos y mostrarlos cuando se necesiten.

## ADDED Requirements

### Requirement: Carga de documentos

El sistema SHALL aceptar PDF, JPEG, PNG y fotos de varias páginas, de hasta 25 MB por documento, y SHALL rechazar otros formatos según su contenido real.

#### Scenario: Orden médica de dos páginas

- **WHEN** el usuario fotografía dos páginas
- **THEN** se guardan como un solo documento en el orden elegido

#### Scenario: Formato no permitido

- **WHEN** se sube un ejecutable con extensión PDF
- **THEN** el sistema lo rechaza y no lo almacena

### Requirement: Clasificación y vínculo

El sistema SHALL clasificar documentos como receta, orden, interconsulta, resultado, informe, epicrisis, bono o reembolso, licencia médica, constancia GES, consentimiento, vacuna u otro, y SHALL permitir vincularlos a atenciones, recetas o casos GES.

#### Scenario: Resultado vinculado

- **WHEN** se carga un resultado y se vincula a un examen con resultado pendiente
- **THEN** el examen deja de figurar como pendiente

### Requirement: Búsqueda

El sistema SHALL permitir buscar por integrante, tipo, fecha, centro y texto del documento, solo entre los documentos accesibles para la cuenta.

#### Scenario: Búsqueda sin permiso

- **WHEN** un texto coincide únicamente con documentos de un integrante no accesible
- **THEN** la búsqueda no devuelve resultados ni indica que existan

### Requirement: Almacenamiento cifrado

El sistema SHALL guardar cada documento cifrado y SHALL verificar su integridad al abrirlo.

#### Scenario: Archivo dañado

- **WHEN** la verificación de integridad falla
- **THEN** el sistema no muestra el archivo y avisa a los administradores para recuperarlo del respaldo

### Requirement: Eliminación recuperable

El sistema SHALL conservar los documentos eliminados durante 30 días antes de borrarlos definitivamente.

#### Scenario: Borrado por error

- **WHEN** un cuidador recupera un documento eliminado hace 5 días
- **THEN** el documento vuelve con sus vínculos originales
