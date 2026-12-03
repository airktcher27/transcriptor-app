# Transcriptor

Transcribe clases y entrevistas con Whisper (faster-whisper) en la GPU, en local.

**v0.1.2 (Fase 1):** cola con arrastrar y soltar, progreso y tiempo restante · modelos Rápido
(large-v3-turbo) y Preciso (large-v3) · exportar a TXT, Markdown, SRT, VTT y Word · historial
con búsqueda de texto completo que salta al minuto exacto en el reproductor · corregir fragmentos
con doble clic · temas Claro, Oscuro y Negro.

**Fase 2 (pendiente):** separar hablantes (diarización) y anonimizar al exportar.

## Instalar (Windows)

1. Clona o descarga el repo en una carpeta **fuera de `Lecturas`** (las dependencias de la GPU
   pesan varios GB y no deben pasar por Syncthing). Por ejemplo `C:\Users\mateo\Apps\Transcriptor`.
2. Doble clic en `instalar.bat`. Crea el entorno, instala todo y deja un acceso directo
   «Transcriptor» en el menú Inicio.
3. La primera transcripción descarga el modelo (~1,6 GB el Rápido, ~3 GB el Preciso). Después ya no.

Requiere Python 3.11–3.13 y un controlador de NVIDIA reciente (CUDA 12). Si la GPU no
responde, la app sigue en CPU y lo indica abajo a la izquierda.

## Privacidad

El historial vive solo en `%LOCALAPPDATA%\Transcriptor` (no se sincroniza). El audio no se copia:
se guarda su ruta. Si grabas a alguien, pide permiso antes.
