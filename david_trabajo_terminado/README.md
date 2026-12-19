# Teclado ocular

Teclado controlado con la mirada para una persona con movilidad muy limitada:
la mirada mueve el resaltado entre teclas, un parpadeo escribe, y el botón
`Hablar` dice el texto y limpia la salida.

## Archivos

- `produccion.py`: versión principal (ventana fija).
- `vision_cara.py`: misma app con ventana redimensionable.
- `index.html`: toda la interfaz (CSS y JS).
- `autocompletado.py`, `frases.py`, `voz.py`, `rutas.py`: módulos de apoyo.
- `es_50k.txt`: diccionario de 50.000 palabras con frecuencia.
- `face_landmarker.task`: modelo de MediaPipe.

## Correr en Linux

```bash
python -m venv primero
primero/bin/activate
pip install -r requirements.txt
primero/bin/python produccion.py
```

La voz en Linux usa espeak-ng del sistema (`sudo pacman -S espeak-ng`);
en Windows usa SAPI5.

## Crear el .exe (Windows)

No se puede desde Linux: PyInstaller no cross-compila. Hay dos caminos:

### A) GitHub Actions (compila en la nube, desde cualquier sistema)

1. Subir este proyecto a GitHub (repo público o privado).
2. Pestaña **Actions** → **Crear .exe de Windows** → **Run workflow**
   (el workflow está en `.github/workflows/build_windows.yml`).
3. Cuando termine, descargar el artefacto `TecladoOcular-windows`:
   adentro está `TecladoOcular.exe`.

### B) En una PC con Windows

```bat
py -m venv primero
primero\Scripts\activate
pip install -r requirements.txt pyinstaller
empaquetar_windows.bat
```

El resultado es `dist\TecladoOcular.exe`.

Si el .exe no abre, recompilar sin `--windowed` para ver el error en la consola.

## Licencias

Ver `LICENCIAS.md`. Se distribuye como carpeta/onefile sin modificar Qt, y no se
incluye espeak-ng (GPL) en Windows.
