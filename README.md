# Transcriptor

Transcribe clases y entrevistas con Whisper (faster-whisper) en la GPU, en local.

**Fase 1:** cola con arrastrar y soltar, progreso y tiempo restante · modelos Rápido
(large-v3-turbo) y Preciso (large-v3) · exportar a TXT, Markdown, SRT, VTT y Word · historial
con búsqueda de texto completo que salta al minuto exacto en el reproductor · corregir fragmentos
con doble clic · temas Claro, Oscuro y Negro.

**v0.2.0 (Fase 2):** separar hablantes con pyannote (al transcribir o después, desde el
historial) · renombrarlos (Entrevistador / Paciente) y corregir a quién pertenece cada fragmento con
clic derecho · anonimizar nombres al exportar (iniciales o seudónimos, con sugerencias).

**v0.4.0:** dos estilos nuevos en Ajustes → Estilo: **Gatitos** (azul tinta, durazno y blanco, letras Fredoka y Nunito) y
**Tinta** (blanco y negro con contornos gruesos, letras Montserrat y Nunito). Los dos tienen barra lateral oscura, una franja de
gotas de tinta arriba y un gato al pie de la barra (de una colección de ilustraciones de uso libre, en `transcriptor/img/`).

**v0.3.0:** los tres estilos del sistema de diseño de tus apps (Ajustes → Estilo: Sereno, Daylight o Panel),
cada uno en modo Claro, Oscuro o Negro, con sus fuentes incluidas en `transcriptor/fuentes/` (licencia OFL).

## Instalar (Windows)

1. Clona o descarga el repo en una carpeta **fuera de `Lecturas`** (las dependencias de la GPU
   pesan varios GB y no deben pasar por Syncthing). Por ejemplo `C:\Users\mateo\Apps\Transcriptor`.
2. Doble clic en `instalar.bat`. Crea el entorno, instala todo y deja un acceso directo
   «Transcriptor» en el menú Inicio.
3. Para separar hablantes: ejecuta también `instalar_hablantes.bat` (PyTorch con GPU, ~3 GB) y
   pega en Ajustes un token gratuito de Hugging Face (los pasos están ahí mismo).
4. La primera transcripción descarga el modelo (~1,6 GB el Rápido, ~3 GB el Preciso). Después ya no.

Requiere Python 3.11–3.13 y un controlador de NVIDIA reciente (CUDA 12). Si la GPU no
responde, la app sigue en CPU y lo indica abajo a la izquierda.

## Privacidad

El historial vive solo en `%LOCALAPPDATA%\Transcriptor` (no se sincroniza). El audio no se copia:
se guarda su ruta. Si grabas a alguien, pide permiso antes.
