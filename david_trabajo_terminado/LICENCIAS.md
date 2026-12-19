# Licencias del ejecutable

El programa se distribuye como **carpeta** (`dist\TecladoOcular\`), no como un único `.exe`.
Eso es a propósito: Qt/PySide6 es LGPL y el usuario final tiene que poder reemplazar
sus DLL sin recompilar nada.

## Componentes principales

| Componente | Licencia |
|---|---|
| Python | PSF-2.0 |
| PySide6 / Qt 6 (Core, Gui, Widgets, WebEngine) | LGPL-3.0 (o GPL, a elección) |
| MediaPipe | Apache-2.0 |
| OpenCV (opencv-contrib-python) | Apache-2.0 |
| NumPy | BSD-3-Clause |
| pywebview | BSD-3-Clause |
| pyttsx3 | MPL-2.0 |
| sounddevice | MIT |
| comtypes / pywin32 (Windows) | MIT / PSF-2.0 |

## Obligaciones prácticas

1. **Entregar la carpeta completa**, no un solo archivo comprimido en un `.exe` de
   PyInstaller `--onefile`. Con `--onefile` las DLL de Qt quedan dentro del ejecutable y
   dificulta el requisito de "poder reemplazar la biblioteca". `--onedir` (lo que hace
   el script) ya cumple.
2. **Incluir los textos de licencia** junto al programa (carpeta `LICENCIAS`):
   - LGPL-3.0 de Qt/PySide6 y de QtWebEngine (más los avisos de Chromium que trae QtWebEngine).
   - Apache-2.0 de MediaPipe y OpenCV (con sus NOTICE).
   - BSD-3 de NumPy y pywebview.
   - MPL-2.0 de pyttsx3.
   - PSF-2.0 de Python.
   En el entorno virtual de Windows cada paquete tiene sus textos en
   `primero\Lib\site-packages\<paquete>-<version>.dist-info\licenses\`.
3. **No modificar** el código de Qt ni de PySide6.
4. **Aviso de copyright visible**: mencionar que incluye Qt (© The Qt Company), Chromium
   (a través de QtWebEngine), MediaPipe (© Google), OpenCV, NumPy.
5. **espeak-ng NO va incluido**: tiene licencia GPL-3.0 y solo se usa en Linux como
   respaldo. En Windows la voz sale por SAPI5 (pyttsx3), así que no se copia nada de
   espeak al paquete.

## Voz

En Windows se usa **SAPI5**, que es parte del sistema operativo: no se redistribuye
ningún motor de voz. Las voces instaladas en Windows son del usuario/sistema.
