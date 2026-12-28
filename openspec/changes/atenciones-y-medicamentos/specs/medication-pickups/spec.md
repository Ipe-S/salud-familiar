# Spec Delta

## Purpose

Controla recetas y retiros de medicamentos en la red pública y privada chilena, para que ningún tratamiento permanente se interrumpa.

## ADDED Requirements

### Requirement: Registro de recetas

El sistema SHALL registrar recetas con fecha de emisión, vencimiento, centro, medicamentos y número de entregas, y SHALL permitir adjuntar su imagen.

#### Scenario: Receta por vencer

- **WHEN** faltan 30 días para que venza la receta de un medicamento permanente
- **THEN** los cuidadores reciben un aviso para gestionar el control o la renovación

### Requirement: Programación de retiros

El sistema SHALL programar retiros con fecha, ventana de atención, lugar (CESFAM, hospital, farmacia comunal, farmacia privada, punto de retiro o despacho a domicilio) y encargado.

#### Scenario: Retiro mensual

- **WHEN** una receta tiene 6 entregas mensuales
- **THEN** el sistema propone las fechas y permite ajustar cada una según lo que indique el centro

### Requirement: Encargado del retiro

El sistema SHALL permitir asignar a un familiar como encargado y mostrarle lo que debe llevar, según lo registrado por la familia para ese centro.

#### Scenario: Tercero retira por un abuelo

- **WHEN** un nieto queda a cargo del retiro
- **THEN** ve lugar, horario, medicamentos y documentos por llevar, aunque no tenga acceso al resto de la ficha

#### Scenario: Retiro sin encargado

- **WHEN** faltan 2 días para un retiro sin encargado
- **THEN** los cuidadores reciben un aviso

### Requirement: Resultado del retiro

El sistema SHALL registrar el retiro como completo, parcial, sin stock o no realizado, con las cantidades recibidas, y SHALL sumar lo recibido al stock.

#### Scenario: Entrega parcial

- **WHEN** se reciben 30 de 60 comprimidos
- **THEN** el stock aumenta en 30 y queda un pendiente por 30 con su fecha de seguimiento

#### Scenario: Medicamento sin stock en el centro

- **WHEN** el retiro se marca "sin stock"
- **THEN** queda un pendiente visible para los cuidadores, con los días que alcanza el stock en casa y los teléfonos de contacto y reclamo configurados

### Requirement: Canales de contacto configurables

El sistema SHALL mantener un catálogo editable de teléfonos y canales de orientación o reclamo, cada uno con fuente y fecha de revisión.

#### Scenario: Dato antiguo

- **WHEN** un canal lleva más de 12 meses sin revisión
- **THEN** la app lo muestra con la advertencia de que puede estar desactualizado
