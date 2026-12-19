@echo off
REM ============================================================
REM  Arma TecladoOcular.exe (un solo archivo) para Windows.
REM  Preparacion (una sola vez, en Windows):
REM      py -m venv primero
REM      primero\Scripts\activate
REM      pip install -r requirements.txt pyinstaller
REM  Despues, ejecutar este archivo desde la carpeta del proyecto.
REM  Resultado: dist\TecladoOcular.exe
REM ============================================================

REM Activar el entorno virtual si existe (necesario si se hace doble clic).
if exist "primero\Scripts\activate.bat" call "primero\Scripts\activate.bat"

pyinstaller --noconfirm --clean --onefile --windowed --name TecladoOcular ^
  --add-data "index.html;." ^
  --add-data "face_landmarker.task;." ^
  --add-data "es_50k.txt;." ^
  --collect-all mediapipe ^
  --collect-all webview ^
  --collect-submodules pyttsx3.drivers ^
  --hidden-import comtypes.gen ^
  produccion.py

REM Si el .exe no abre o no se ve el error, compilar de nuevo sin
REM --windowed: queda una consola que muestra el problema.

pause
