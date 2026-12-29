# Tasks

## 1. Ficha de emergencia

- [x] 1.1 Implementar datos de la ficha y revisión cada 6 meses; verificar que un campo vacío muestra "sin información"
- [ ] 1.2 Crear la pantalla sin conexión y la versión reducida opcional; verificar en modo avión y con la app bloqueada
- [x] 1.3 Agregar llamadas de emergencia; verificar que se abre el marcador con el número correcto, sin llamar

## 2. Documentos

- [x] 2.1 Implementar almacenamiento AES-256-GCM y huella; verificar que un archivo alterado se detecta
- [x] 2.2 Implementar carga con validación de contenido y tamaño; verificar archivos falsos, vacíos y de más de 25 MB
- [ ] 2.3 Implementar captura de varias páginas; verificar legibilidad de una receta manuscrita y una impresa
- [x] 2.4 Implementar OCR local en un contenedor sin red y búsqueda con permisos; verificar que no hay resultados de integrantes no accesibles
- [x] 2.5 Implementar papelera de 30 días; verificar recuperación con vínculos y borrado al vencer
- [ ] 2.6 Incluir documentos y clave en la guía de restauración; verificar abriendo un documento restaurado en un equipo limpio

## 3. Seguimiento GES

- [x] 3.1 Preparar el catálogo desde la Superintendencia de Salud con decreto y enlaces; verificar cantidad y nombres contra la fuente oficial
- [x] 3.2 Implementar casos, etapas y plazos con origen; verificar que no existe ningún plazo calculado
- [x] 3.3 Implementar avisos y canales de reclamo; verificar con reloj simulado
- [x] 3.4 Documentar la actualización del catálogo en `docs/ges.md`; verificar cargando una versión de prueba

## 4. Exportación

- [ ] 4.1 Implementar el resumen PDF por secciones; verificar que excluye registros privados y abre bien en el teléfono
- [ ] 4.2 Implementar la exportación cifrada; verificar que se abre fuera del sistema y que las cantidades coinciden
- [ ] 4.3 Implementar la exportación al calendario; verificar que el título inicial es genérico

## 5. Integración

- [ ] 5.1 Simular una consulta completa: hora, orden adjunta, examen, resultado, caso GES y resumen; verificar cada vínculo y su registro en el historial
