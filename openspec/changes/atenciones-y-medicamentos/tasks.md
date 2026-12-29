# Tasks

## 1. Atenciones

- [x] 1.1 Crear migraciones de `care_event` y `therapy_series`; verificar que suben y bajan sin errores
- [x] 1.2 Implementar tipos, estados y transiciones; verificar con pruebas de cada escenario de `care-events`
- [x] 1.3 Implementar preparación, acompañante, series y resultados pendientes; verificar el caso de ayuno del día anterior
- [x] 1.4 Implementar agenda combinada y choque de horario; verificar que un registro privado no aparece a terceros
- [ ] 1.5 Crear pantallas de agenda y atención; verificar que registrar una hora toma menos de 1 minuto en un teléfono real

## 2. Medicamentos y stock

- [ ] 2.1 Implementar tratamientos versionados y movimientos de stock; verificar que el stock coincide tras retiro, toma, ajuste y pérdida
- [ ] 2.2 Implementar el generador de tomas con identificador determinista; verificar los cambios de hora de Chile, año bisiesto e intervalos de 8 horas
- [ ] 2.3 Implementar confirmación, omisión y protección contra doble toma; verificar dos confirmaciones simultáneas
- [ ] 2.4 Crear pantallas con resumen previo al guardado; verificar que ningún texto sugiere dosis o conducta clínica

## 3. Recetas y retiros

- [ ] 3.1 Implementar recetas, entregas y retiros; verificar resultados completo, parcial, sin stock y no realizado
- [ ] 3.2 Implementar acceso limitado del encargado; verificar que no puede abrir la ficha completa
- [ ] 3.3 Cargar el catálogo inicial de contactos con fuente y fecha; verificar cada teléfono en su sitio oficial

## 4. Sincronización

- [ ] 4.1 Implementar cursor de cambios, cola local y claves de idempotencia; verificar reenvíos y cortes a mitad de envío
- [ ] 4.2 Implementar la base local cifrada y su borrado; verificar que el archivo no se puede leer sin la clave
- [ ] 4.3 Implementar pantalla de conflictos; verificar con dos teléfonos editando la misma dosis sin conexión

## 5. Avisos

- [ ] 5.1 Implementar alarmas locales con reinicio y cambio de zona horaria; verificar en modo avión y después de reiniciar
- [ ] 5.2 Implementar `notification_outbox` y el envío FCM; verificar con una prueba que el mensaje no contiene datos de salud
- [ ] 5.3 Implementar escalamiento y su cancelación; verificar con reloj simulado y sin avisos duplicados
- [ ] 5.4 Implementar sincronización periódica de respaldo; verificar en un teléfono con FCM bloqueado
- [ ] 5.5 Crear el asistente de permisos y la alarma de prueba; verificar en las marcas de teléfono que usa la familia
- [ ] 5.6 Documentar la configuración por marca en `docs/avisos.md`; verificar siguiendo la guía en un teléfono recién instalado

## 6. Integración

- [ ] 6.1 Ejecutar 7 días de prueba con datos ficticios en dos teléfonos; verificar que suena el 100 % de las alarmas y registrar los retrasos
- [ ] 6.2 Apagar el servidor durante 24 horas; verificar que las alarmas suenan y que los registros se sincronizan al volver
