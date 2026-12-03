@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Transcriptor: componente para separar hablantes ===
if not exist .venv\Scripts\python.exe (
    echo Primero ejecuta instalar.bat
    pause
    exit /b 1
)
echo Instalando pyannote.audio y PyTorch con GPU (descarga grande, ~3 GB)...
rem torch y torchaudio deben ser de la misma version y con CUDA. torchaudio llega hasta 2.11,
rem asi que se fija torch 2.11 (si no, pip elige el torch mas nuevo de PyPI, que en Windows es solo CPU).
.venv\Scripts\python -m pip install "pyannote.audio>=3.3" "torch==2.11.*" "torchaudio==2.11.*" --index-url https://download.pytorch.org/whl/cu128 --extra-index-url https://pypi.org/simple
if errorlevel 1 goto error
.venv\Scripts\python -c "import torch, torchaudio; print('torch', torch.__version__, '| torchaudio', torchaudio.__version__, '| GPU:', torch.cuda.is_available())"
if errorlevel 1 goto error
echo.
echo Listo. Abre el Transcriptor y pega tu token de Hugging Face en Ajustes.
pause
exit /b 0
:error
echo Fallo la instalacion. Copia el error de arriba.
pause
exit /b 1
