# Tasks

## 1. Base del proyecto y despliegue

- [x] 1.1 Crear `server/`, `android/` y `deploy/` con README, y verificar que ambos proyectos compilan en limpio
- [x] 1.2 Crear `docker-compose.yml` con `api`, `worker` y `db`, sin root y con puerto solo en `127.0.0.1:8090`; verificar con `docker compose up` que `/health` responde 200
- [x] 1.3 Configurar Alembic y la primera migración; verificar que sube y baja sin errores sobre una base vacía
- [ ] 1.4 Publicar con `tailscale serve` en 8443 y limitar la regla de acceso a ese puerto; verificar desde un teléfono que la API responde y que SSH, Cockpit y Portainer no
- [x] 1.5 Agregar pruebas automáticas en cada commit; verificar que una prueba rota detiene la integración

## 2. Cuentas y sesiones

- [x] 2.1 Implementar cuentas con Argon2id e inicio de sesión con límite de intentos; verificar con pruebas de los escenarios de `user-auth`
- [x] 2.2 Implementar token de renovación rotatorio por dispositivo y revocación; verificar que un token reutilizado cierra la sesión
- [x] 2.3 Implementar código de recuperación y comando de emergencia en el servidor; verificar que vence en 1 hora y sirve una vez
- [x] 2.4 Documentar altas, bajas y recuperación en `docs/cuentas.md`; verificar siguiendo los pasos con una cuenta de prueba

## 3. Familia y permisos

- [ ] 3.1 Implementar integrantes, previsión y centros de salud; verificar validación de RUN con casos válidos, inválidos y dígito K
- [ ] 3.2 Implementar invitaciones de un solo uso; verificar códigos vigentes, vencidos y reutilizados
- [ ] 3.3 Implementar `authorize()` y permisos por integrante; verificar una matriz de pruebas de rol, nivel y registro privado
- [ ] 3.4 Agregar una prueba que recorra todas las rutas y falle si alguna no aplica autorización; verificar agregando una ruta insegura temporal
- [ ] 3.5 Implementar reglas de menores y aviso a los 18 años; verificar con fechas simuladas

## 4. Historial

- [ ] 4.1 Registrar cambios y accesos en la misma transacción que el dato; verificar que un error revierte ambos
- [ ] 4.2 Filtrar datos personales de los registros técnicos; verificar con una prueba que busca RUN y nombres de medicamentos en la salida

## 5. Aplicación Android base

- [ ] 5.1 Generar el cliente desde OpenAPI e implementar inicio de sesión; verificar en un teléfono real a través de Tailscale
- [ ] 5.2 Implementar bloqueo biométrico y almacenamiento protegido por Keystore; verificar el bloqueo tras 5 minutos en segundo plano
- [ ] 5.3 Crear pantallas de familia, integrante, permisos y dispositivos; verificar con texto del sistema al 200 % y TalkBack
- [ ] 5.4 Crear la cuenta de distribución limitada de Android, registrar el paquete y firmar el APK; verificar la instalación en un segundo teléfono y guardar la clave de firma en el respaldo

## 6. Respaldo y recuperación

- [ ] 6.1 Programar restic con volcado de PostgreSQL, documentos y retención 7/4/12; verificar con `restic check`
- [ ] 6.2 Configurar la copia externa y el aviso de falla; verificar desconectando el destino
- [ ] 6.3 Escribir `docs/restauracion.md`; verificar con una restauración completa en un equipo limpio en menos de 2 horas

## 7. Integración

- [ ] 7.1 Ejecutar el recorrido completo de invitar, ingresar, asignar permiso, consultar y revocar con dos teléfonos; verificar que el teléfono revocado pierde acceso y datos locales
