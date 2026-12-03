@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Transcriptor: componente para separar hablantes ===
if not exist .venv\Scripts\python.exe (
    echo Primero ejecuta instalar.bat
    pause
    exit /b 1
)
echo Instalando PyTorch con soporte de GPU (descarga grande, ~3 GB)...
.venv\Scripts\python -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 goto error
echo Instalando pyannote.audio...
.venv\Scripts\python -m pip install "pyannote.audio>=3.3"
if errorlevel 1 goto error
echo.
echo Listo. Abre el Transcriptor y pega tu token de Hugging Face en Ajustes.
pause
exit /b 0
:error
echo Fallo la instalacion. Copia el error de arriba.
pause
exit /b 1
