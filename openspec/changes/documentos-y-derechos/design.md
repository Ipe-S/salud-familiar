# Design

## Context

Usa la arquitectura, los permisos y el cifrado definidos en `fundacion-familiar`. El decreto GES vigente desde diciembre de 2025 considera 90 problemas de salud. Los plazos dependen del problema y de la etapa, y el decreto se actualiza periódicamente.

## Goals / Non-Goals

**Goals:**

- Encontrar un documento en menos de 30 segundos.
- Mostrar la ficha de emergencia sin red.

**Non-Goals:**

- Determinar si una persona tiene derecho a una garantía GES.
- Leer documentos con servicios de inteligencia artificial externos.
- Enlaces públicos en internet para compartir documentos.

## Decisions

### D1. Archivos en disco cifrado, metadatos en PostgreSQL

Cada archivo se guarda con nombre aleatorio y cifrado AES-256-GCM. La base conserva título, tipo, fecha, integrante, tamaño y huella SHA-256.

Alternativas: MinIO u otro almacén S3 (un servicio más sin beneficio a esta escala); guardar archivos en la base (respaldos más lentos). Paperless-ngx es excelente para documentos, pero sus permisos no siguen el modelo por integrante.

### D2. Procesamiento local

La app endereza y comprime la foto antes de subirla. El texto se extrae en el servidor con OCRmyPDF y Tesseract en español, solo para buscar. El texto extraído nunca rellena dosis ni horarios por sí solo.

### D3. Plazos GES ingresados, no inferidos

El catálogo GES se carga desde un archivo versionado con número, nombre, decreto y enlace a la ficha oficial. La fecha límite la ingresa el usuario desde su documentación, con el origen del dato. La app no calcula derechos ni plazos.

Alternativa: codificar todos los plazos del decreto. Se descarta porque un error o un cambio de decreto daría una fecha falsa en algo importante.

### D4. Compartir como archivo

El resumen se genera como PDF en el servidor y se comparte con el menú de Android o en pantalla. Antes de generarlo, el usuario elige las secciones.

### D5. Ficha de emergencia opcional en pantalla bloqueada

La ficha vive en la base local cifrada. Mostrarla sin desbloquear la app es una elección del titular, con un subconjunto separado de datos.

## Risks / Trade-offs

- [Un PDF compartido queda fuera de control] → Selección de secciones, fecha visible y registro en el historial.
- [Ficha de emergencia desactualizada] → Muestra la fecha de revisión y pide confirmarla cada 6 meses.
- [Pérdida de la clave de documentos] → Copia fuera del servidor y prueba en cada simulacro de restauración.
- [Archivo malicioso] → Lista de formatos permitidos, límite de tamaño y procesamiento en un contenedor sin red.

## Migration Plan

1. Habilitar primero la ficha de emergencia, luego documentos y al final GES.
2. Digitalizar solo documentos vigentes; el archivo histórico es opcional.

Reversa: ocultar los módulos. Los archivos y metadatos se conservan.
