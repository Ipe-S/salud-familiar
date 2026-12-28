# Spec Delta

## Purpose

Entrega en segundos los datos mínimos de un integrante para una urgencia, incluso sin conexión ni acceso al servidor.

## ADDED Requirements

### Requirement: Contenido de la ficha

El sistema SHALL mantener por integrante una ficha con nombre, edad, previsión, grupo sanguíneo si se conoce, alergias, condiciones relevantes, medicamentos vigentes, dispositivos implantados y contactos de emergencia.

#### Scenario: Medicamentos al día

- **WHEN** se suspende un medicamento
- **THEN** deja de aparecer en la ficha después de la siguiente sincronización

#### Scenario: Dato desconocido

- **WHEN** no se han registrado alergias
- **THEN** la ficha muestra "sin información" y no "sin alergias"

### Requirement: Disponibilidad sin conexión

La ficha de cada integrante accesible SHALL estar disponible sin conexión y SHALL mostrar la fecha de su última actualización.

#### Scenario: Urgencia sin señal

- **WHEN** un cuidador abre la ficha sin internet
- **THEN** la ficha se muestra completa con la fecha de actualización

### Requirement: Acceso desde la pantalla bloqueada

El titular o su responsable SHALL poder habilitar una versión reducida visible sin desbloquear la app. Esta opción SHALL estar desactivada inicialmente.

#### Scenario: Ficha habilitada

- **WHEN** la opción está activa y una persona usa el acceso de emergencia de la app
- **THEN** ve solo los campos autorizados y los contactos

### Requirement: Números de emergencia

La ficha SHALL ofrecer llamada directa al SAMU (131), Bomberos (132), Carabineros (133) y los contactos familiares. La app MUST NOT presentarse como reemplazo de un servicio de urgencia.

#### Scenario: Llamar al SAMU

- **WHEN** el usuario toca "Llamar al 131"
- **THEN** se abre el marcador del teléfono con el número listo, aun sin conexión al servidor

### Requirement: Revisión periódica

El sistema SHALL pedir al responsable que confirme la ficha cada 6 meses.

#### Scenario: Ficha sin revisar

- **WHEN** pasan 6 meses desde la última confirmación
- **THEN** el responsable recibe un aviso y la ficha indica que está sin revisar
