# Resumen visual: teclado ocular

## Contexto

Teclado controlado con la mirada para una persona que no puede hablar y solo mueve el ojo derecho. La mirada mueve un resaltado entre teclas y un parpadeo escribe la tecla resaltada. Es un trabajo para un cliente.

## Objetivo de esta etapa

Trabajar **solo la parte visual de `index.html`**: estética, legibilidad, tamaños, colores, contraste y claridad del foco. No tocar la lógica de mirada, MediaPipe, licencias ni git.

## Stack actual

- Python 3.14, entorno virtual en `primero/`.
- Ventana: `pywebview` + **PySide6** (LGPL) mostrando `index.html`.
- Ojo: **MediaPipe FaceLandmarker** (`face_landmarker.task`) + OpenCV.
- Voz: `pyttsx3` (SAPI5 en Windows, espeak-ng en Linux).
- Autocompletado: `autocompletado.py` con el diccionario `es_50k.txt` (50.000 palabras con frecuencia). No guarda historial de palabras usadas.
- Frases: `frases.py` (frecuentes + historial de recientes).

## Archivos

- **`index.html`**: todo lo visual (CSS inline y JS de la interfaz). Es el archivo principal de esta etapa.
- `index.css`: vacío, no se usa.
- `produccion.py`: versión principal, con calibración guiada.
- `vision_cara.py`: misma lógica, con ventana redimensionable.
- `autocompletado.py`, `frases.py`, `voz.py`: módulos de apoyo.
- `es_50k.txt`, `face_landmarker.task`: datos y modelo.

## Cómo es la interfaz hoy

- Ventana de 820 × 540, tema oscuro, tipografía del sistema.
- Arriba: línea de estado (`#estado`).
- Caja de salida de texto grande (`#salida`, 28 px) con cursor `|`.
- Teclado por filas:
  1. Segunda barra de sugerencias (4 casilleros, azul verdoso).
  2. Primera barra de sugerencias (4 casilleros, azul verdoso), sin repetir palabras ya escritas. Las mejores quedan en esta barra, la más cercana al teclado.
  3. Dígitos.
  4. `qwertyuiop`.
  5. `asdfghjklñ`.
  6. `zxcvbnm,.`.
  7. `BorrarTodo, Espacio, Borrar, Hablar, Recal`. `Hablar` registra la línea, la dice y limpia la salida. `BorrarTodo` va al extremo opuesto para evitar un borrado accidental.
- Al navegar, los casilleros de sugerencia vacíos se saltean: el foco no se detiene en ellos.
- **Columna derecha** (verde): hasta 7 frases recientes, una por fila. Es la única lista de frases: se navega con la mirada, derecha entra, arriba/abajo recorre, izquierda sale.
- Estados: foco azul con glow, tecla pulsada verde, casilleros vacíos con `–`.

## Navegación con la mirada

- La mirada mueve el foco entre teclas.
- Un parpadeo de 0.25 a 1.2 s equivale a un clic.
- Mirar hacia abajo no debe contar como parpadeo: se distingue por la posición del iris.
- Con el mouse también se puede elegir: pasar por encima de una tecla mueve el foco y un clic la pulsa (útil para probar sin webcam).

## Restricciones de diseño

- Usuario con movilidad muy limitada: objetivos grandes, foco muy visible, nada pequeño.
- Pocas filas y teclas bien separadas para no equivocarse con la mirada.
- Alto contraste y texto legible a distancia.
- Todo debe entrar en 820 × 540 (o adaptarse si la ventana es redimensionable).
- Etiquetas en español rioplatense.
- No romper la navegación por filas ni la columna lateral.

## Qué se puede cambiar

- Colores, tipografía, tamaños, espaciados, bordes, sombras y estados (foco, pulsada, activa, vacía, sugerencia, frase, reciente).
- Layout de las filas y de la columna derecha.
- Feedback visual con transiciones suaves, sin animaciones molestas.

## Qué NO cambiar

- La lógica de Python (`produccion.py`, `vision_cara.py`, etc.).
- Los IDs y funciones que usa Python: `estado()`, `objetivo()`, `moverFoco()`, `pulsarFoco()`.
- La API `window.pywebview.api.*`.
- La estructura de filas que espera la navegación.

## Cómo probar

- Con pantalla y webcam: `primero/bin/python produccion.py` o `vision_cara.py`.
- Abrir `index.html` solo no alcanza: espera el evento `pywebviewready`. Se puede inyectar un mock de `window.pywebview.api` y disparar el evento, o usar la app real.
- En el entorno del agente no hay pantalla, así que las capturas las tiene que hacer el usuario.

## Estado

- Rama `test`.
- Sin pendientes de licencias para Windows: PySide6 (LGPL), sin PyQt ni PyAutoGUI; la voz usa SAPI5.
- El próximo paso es solo diseño visual.
