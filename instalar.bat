@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Transcriptor: instalacion ===
if not exist .venv (
    py -3 -m venv .venv 2>nul || python -m venv .venv
)
if not exist .venv\Scripts\python.exe (
    echo No encontre Python. Instala Python 3.11-3.13 desde python.org y vuelve a intentar.
    pause
    exit /b 1
)
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt
if errorlevel 1 (
    echo Fallo la instalacion de dependencias.
    pause
    exit /b 1
)
echo Creando acceso directo en el menu Inicio...
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Programs')+'\Transcriptor.lnk'); $s.TargetPath='%~dp0.venv\Scripts\pythonw.exe'; $s.Arguments='\"%~dp0app.py\"'; $s.WorkingDirectory='%~dp0'; $s.Save()"
echo.
echo Listo. Abre "Transcriptor" desde el menu Inicio o con Transcriptor.bat
pause
