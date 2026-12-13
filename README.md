# Transcriptor

Transcribe clases y entrevistas con Whisper (faster-whisper), en local: en la GPU si hay una NVIDIA y si no en la CPU.
Funciona en Windows y en Linux (CachyOS / Arch).

**Fase 1:** cola con arrastrar y soltar, progreso y tiempo restante · modelos Rápido
(large-v3-turbo) y Preciso (large-v3) · exportar a TXT, Markdown, SRT, VTT y Word · historial
con búsqueda de texto completo que salta al minuto exacto en el reproductor · corregir fragmentos
con doble clic · temas Claro, Oscuro y Negro.

**v0.2.0 (Fase 2):** separar hablantes con pyannote (al transcribir o después, desde el
historial) · renombrarlos (Entrevistador / Paciente) y corregir a quién pertenece cada fragmento con
clic derecho · anonimizar nombres al exportar (iniciales o seudónimos, con sugerencias).

**v0.7.0:** estilo **Sobrio** (el de todas tus apps): en Ajustes → Estilo elige *Sobrio* y luego su
**Tono** (12: Azul, Lila, Dorado, Grafito…), en Claro, Oscuro o Negro, con barra lateral oscura y la letra Plus
Jakarta Sans incluida. Nuevo ajuste **Movimiento** (*Según el sistema*, *Completo*, *Suave* o *Apagado*): fundidos
cortos (máx. 200 ms) al cambiar de página, al abrir una transcripción, al llegar una tarea a la cola, en los
diálogos y al cambiar de estilo; en *Completo* la página que llega además sube un poco y la barra de progreso
avanza suave. *Suave* deja solo fundidos y *Apagado* no anima nada. La transcripción no cambia.
La paleta viene de `diseno-apps` (`transcriptor/sobrio_qt.py`, copia sin cambios).

**v0.6.0:** se abre una sola ventana: si ya está abierto, volver a abrirlo la trae al frente. Eco (el buscador
por significado) puede abrir una clase justo en el minuto: `app.py --abrir ID --fragmento N`.

**v0.5.0:** funciona también en **Linux** (`instalar.sh`, lanzador en el menú de aplicaciones). En equipos
**sin GPU** usa la CPU con modelos pensados para ella: *Rápido* = `small` y *Preciso* = `large-v3-turbo`, y no
instala CUDA; el componente de hablantes instala PyTorch solo para CPU (~200 MB).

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

## Instalar (Linux: CachyOS / Arch)

1. Instala `uv` (crea un Python 3.12 solo para el programa, porque el de CachyOS es demasiado nuevo
   para PySide6 y CTranslate2) y git si no lo tienes:
   ```bash
   sudo pacman -S --needed uv git
   ```
2. Clona el repo fuera de `Lecturas` y ejecuta el instalador:
   ```bash
   git clone https://github.com/airktcher27/transcriptor-app ~/Apps/Transcriptor
   cd ~/Apps/Transcriptor && ./instalar.sh
   ```
   Deja «Transcriptor» en el menú de aplicaciones. Si el equipo tiene GPU NVIDIA (con `nvidia-smi`
   funcionando) instala además las librerías de CUDA; si no, todo va en CPU.
3. Para separar hablantes: `./instalar_hablantes.sh` y el token de Hugging Face en Ajustes.
4. Para actualizar: `git pull` en la carpeta (y `./instalar.sh` si cambió `requirements.txt`).

**Sin GPU, tiempos orientativos:** *Rápido* (`small`) tarda una fracción de lo que dura el audio en
un procesador moderno; *Preciso* (`large-v3-turbo`) puede tardar lo mismo que el audio o más en un
equipo modesto, así que conviene para grabaciones cortas o dejarlo corriendo. La separación de
hablantes en CPU también es lenta en audios largos.

## Privacidad

El historial vive solo en `%LOCALAPPDATA%\Transcriptor` (Windows) o `~/.local/share/Transcriptor` (Linux), y no se sincroniza. El audio no se copia:
se guarda su ruta. Si grabas a alguien, pide permiso antes.
