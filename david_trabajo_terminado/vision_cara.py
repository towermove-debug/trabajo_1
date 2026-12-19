import json
import threading
import time
from collections import Counter, deque

import cv2
import mediapipe as mp
import numpy as np
import webview
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

from autocompletado import Autocompletado
from frases import Frases
from rutas import recurso
from voz import Voz

# ================= CONFIGURACIÓN =================
TITULO = "Teclado ocular"
MODELO = recurso("face_landmarker.task")
RUTA_HTML = recurso("index.html")
CAM_INDEX = 0
CAM_W, CAM_H = 640, 480

# Ventana: ANCHO/ALTO son solo el tamaño inicial, la ventana se puede
# redimensionar libremente (la interfaz en index.html se adapta sola).
ANCHO = 820
ALTO = 540
ANCHO_MIN = 720
ALTO_MIN = 520

# Calibración guiada: (paso, segundos, instrucción)
RETARDO_CAL_S = 0.6
CALIBRACION = [
    ("centro",    3.0, "Mirá el punto rojo del centro"),
    ("arriba",    2.5, "Mirá hacia ARRIBA ↑ moviendo solo los ojos"),
    ("centro",    1.5, "Volvé al centro"),
    ("abajo",     2.5, "Mirá hacia ABAJO ↓ moviendo solo los ojos"),
    ("centro",    1.5, "Volvé al centro"),
    ("izquierda", 2.5, "Mirá hacia la IZQUIERDA ←"),
    ("centro",    1.5, "Volvé al centro"),
    ("derecha",   2.5, "Mirá hacia la DERECHA →"),
    ("centro",    1.5, "Volvé al centro"),
    ("cerrado",   2.0, "Cerrá el ojo derecho del todo y mantenelo cerrado"),
    ("centro",    1.5, "Abrilo y volvé al centro"),
]
AMP_MIN = 0.01           # movimiento mínimo del iris para considerar válido un eje
AMP_MIN_EAR = 0.02       # movimiento mínimo de los párpados para considerar válido el eje
AMP_DEF = 0.05           # alcance de respaldo si el iris casi no se movió
EAR_UMBRAL_DEF = 0.22    # umbral de parpadeo si no se calibró el ojo cerrado
EAR_DURO_DEF = 0.15     # cierre seguro si no se calibró el ojo cerrado
MIRA_ABAJO = 0.45       # v_iris por debajo de esto: mira abajo, no parpadea
UMBRAL_DURO_FRAC = 0.2   # fracción del recorrido abierto-cerrado para cierre seguro

# Señal combinada
SUAV = 0.5               # suavizado del iris: más bajo = más estable
ADAPTA = 0.003           # corrección lenta del centro en zona neutra
PESO_PARPADO = 0.7      # 0 = solo iris, 1 = solo párpados

# Dirección (en fracción del alcance calibrado)
UMBRAL_V = 0.5           # vertical: cuánto debe llegar la señal para contar
UMBRAL_H = 0.5           # horizontal
PESO_VERTICAL = 1.0      # >1 favorece la vertical cuando hay desvío lateral
ESTABLE_N = 7            # frames para estabilizar la dirección
PASO_S = 0.52            # segundos entre pasos del selector (15 % más rápido que 0.6)

# Parpadeo para escribir
CLIC_MIN = 0.25          # cierre mínimo para contar como clic
CLIC_MAX = 1.2           # cierre máximo; más largo se ignora
GRACIA_S = 0.4           # tiempo tras abrir el ojo sin mover el foco

DEBUG = False           # True imprime valores y eventos en la terminal

# Landmarks de MediaPipe Face Mesh (ojo derecho)
R_IRIS, R_OUT, R_IN, R_TOP, R_BOT = 468, 33, 133, 159, 145

recal_pendiente = threading.Event()
parar = threading.Event()

autocomp = Autocompletado()
frases = Frases()
voz = Voz()


# ================= MEDICIÓN DEL OJO =================
def crear_detector():
    opciones = vision.FaceLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=MODELO),
        running_mode=vision.RunningMode.VIDEO,
        num_faces=1,
        min_face_detection_confidence=0.3,
        min_face_presence_confidence=0.3,
        min_tracking_confidence=0.3,
    )
    return vision.FaceLandmarker.create_from_options(opciones)


def analizar(lm):
    """Devuelve (rx, ry, ear) del ojo derecho.
    rx, ry: posición del iris respecto al centro del ojo, normalizada por el ancho.
    ear: distancia entre párpados dividida por el ancho (abierto ~0.3, cerrado ~0.05).
    El centro vertical sale de las esquinas, no de los párpados, que se mueven al mirar."""
    ancho = np.hypot(lm[R_OUT].x - lm[R_IN].x, lm[R_OUT].y - lm[R_IN].y) + 1e-6
    cx = (lm[R_OUT].x + lm[R_IN].x) / 2
    cy = (lm[R_OUT].y + lm[R_IN].y) / 2
    rx = (lm[R_IRIS].x - cx) / ancho
    ry = (lm[R_IRIS].y - cy) / ancho
    alto = np.hypot(lm[R_TOP].x - lm[R_BOT].x, lm[R_TOP].y - lm[R_BOT].y)
    return rx, ry, alto / ancho


class Suavizador:
    """Suavizado exponencial de la posición del iris."""

    def __init__(self):
        self.rx = None
        self.ry = None

    def actualizar(self, rx, ry):
        if self.rx is None:
            self.rx, self.ry = rx, ry
        else:
            self.rx += SUAV * (rx - self.rx)
            self.ry += SUAV * (ry - self.ry)
        return self.rx, self.ry

    def reiniciar(self):
        self.rx = self.ry = None


# ================= CALIBRACIÓN =================
class Calibrador:
    """Mide iris y párpados en cada posición y aprende el sentido de cada eje,
    así que no hace falta invertir signos a mano."""

    def __init__(self):
        self.reiniciar()

    def reiniciar(self):
        self.paso = 0
        self.t_ini = time.perf_counter()
        self.muestras = {}
        self.ref = None

    def terminado(self):
        return self.ref is not None

    def instruccion(self):
        return CALIBRACION[self.paso][2]

    def es_centro(self):
        return CALIBRACION[self.paso][0] == "centro"

    def actualizar(self, rx, ry, ear):
        if self.terminado():
            return
        _, dur, _ = CALIBRACION[self.paso]
        t = time.perf_counter() - self.t_ini
        if rx is not None and t >= RETARDO_CAL_S:
            self.muestras.setdefault(self.paso, []).append((rx, ry, ear))
        if t >= dur:
            self.paso += 1
            self.t_ini = time.perf_counter()
            if self.paso >= len(CALIBRACION):
                self._calcular()

    def _medias(self, nombre):
        pts = []
        for i, (n, _, _) in enumerate(CALIBRACION):
            if n == nombre:
                pts += self.muestras.get(i, [])
        return np.mean(pts, axis=0) if pts else None

    def _calcular(self):
        c = self._medias("centro")
        up = self._medias("arriba")
        dn = self._medias("abajo")
        iz = self._medias("izquierda")
        de = self._medias("derecha")
        cl = self._medias("cerrado")

        if any(v is None for v in (c, up, dn, iz, de)):
            print("Calibración incompleta: no hay muestras suficientes. Repetí con Recal.")
            self.reiniciar()
            return

        def eje(a, b, idx, minimo):
            """Sentido (+1 o -1) y mitad del recorrido entre dos posiciones opuestas."""
            L = abs(a[idx] - b[idx]) / 2
            s = 1.0 if a[idx] >= b[idx] else -1.0
            return s, (L if L >= minimo else AMP_DEF), L >= minimo

        s_v, L_v, ok_v = eje(up, dn, 1, AMP_MIN)       # iris: + = arriba
        s_e, L_e, ok_e = eje(up, dn, 2, AMP_MIN_EAR)   # párpados: + = más abierto arriba
        s_h, L_h, ok_h = eje(de, iz, 0, AMP_MIN)       # iris: + = derecha

        if not ok_v:
            print("Aviso: el iris casi no se movió al mirar arriba/abajo.")
        if not ok_e:
            print("Aviso: los párpados casi no cambiaron; la vertical usa solo el iris.")
        if not ok_h:
            print("Aviso: el iris casi no se movió a los costados.")

        # Umbral de parpadeo: a mitad de camino entre ojo abierto y cerrado.
        # El umbral duro exige un cierre casi total, para no confundirlo con mirar abajo.
        if cl is not None and cl[2] < c[2]:
            thr = float(c[2] - 0.5 * (c[2] - cl[2]))
            thr_duro = float(cl[2] + UMBRAL_DURO_FRAC * (c[2] - cl[2]))
        else:
            thr = EAR_UMBRAL_DEF
            thr_duro = EAR_DURO_DEF
            print(f"Aviso: no se detectó el ojo cerrado; se usa EAR {thr}.")

        self.ref = {
            "rxc": float(c[0]), "ryc": float(c[1]), "earc": float(c[2]),
            "s_v": s_v, "L_v": L_v,
            "s_e": s_e, "L_e": L_e, "ok_e": ok_e,
            "s_h": s_h, "L_h": L_h,
            "thr": thr, "thr_duro": thr_duro,
        }
        print(f"Calibración lista. Umbral de parpadeo: EAR < {thr:.3f} (duro {thr_duro:.3f})")

    def vertical_iris(self, ry):
        """Componente vertical del iris sola: -1 abajo, +1 arriba (sin párpados)."""
        r = self.ref
        return (ry - r["ryc"]) * r["s_v"] / r["L_v"]

    def proyectar(self, rx, ry, ear):
        """Devuelve (h, v) aprox. entre -1 y +1. h positivo = derecha, v positivo = arriba."""
        r = self.ref
        h = (rx - r["rxc"]) * r["s_h"] / r["L_h"]
        v_iris = self.vertical_iris(ry)
        if r["ok_e"] and PESO_PARPADO > 0:
            v_par = (ear - r["earc"]) * r["s_e"] / r["L_e"]
            v = (1 - PESO_PARPADO) * v_iris + PESO_PARPADO * v_par
        else:
            v = v_iris
        return h, v

    def adaptar(self, rx, ry, ear):
        """Mueve el centro despacio hacia el reposo natural del ojo."""
        r = self.ref
        r["rxc"] += ADAPTA * (rx - r["rxc"])
        r["ryc"] += ADAPTA * (ry - r["ryc"])
        r["earc"] += ADAPTA * (ear - r["earc"])


def direccion(h, v):
    """Una sola dirección: (1,0), (-1,0), (0,1), (0,-1) o (0,0).
    dy = -1 es arriba (fila anterior) y dy = +1 es abajo."""
    if abs(v) >= UMBRAL_V and abs(v) * PESO_VERTICAL >= abs(h):
        return (0, -1 if v > 0 else 1)
    if abs(h) >= UMBRAL_H:
        return (1 if h > 0 else -1, 0)
    return (0, 0)


class EstabilizadorDireccion:
    """La dirección cambia solo cuando la mayoría de los últimos frames coincide."""

    def __init__(self):
        self.hist = deque(maxlen=ESTABLE_N)

    def actualizar(self, d):
        self.hist.append(d)
        return Counter(self.hist).most_common(1)[0][0]

    def reiniciar(self):
        self.hist.clear()


class Parpadeo:
    """Clasifica cada cierre de ojo como clic, corto o largo, con el umbral calibrado.
    Un entrecierre por mirar abajo no cuenta como parpadeo: se compara la distancia
    de los párpados (EAR) con la posición vertical del iris."""

    def __init__(self, umbral, umbral_duro):
        self.umbral = umbral
        self.umbral_duro = umbral_duro
        self.t_cierre = None
        self.t_reapertura = -1e9

    def cerrado(self):
        return self.t_cierre is not None

    def estable(self, ahora):
        """True si el ojo está abierto (o mirando abajo) y ya pasó el tiempo de gracia."""
        return not self.cerrado() and (ahora - self.t_reapertura) >= GRACIA_S

    def actualizar(self, ear, v_iris, ahora):
        if ear is None:
            self.t_cierre = None
            return None
        if ear < self.umbral:
            mirando_abajo = v_iris is not None and v_iris < -MIRA_ABAJO
            # Si el iris está abajo, el entrecierre es mirada, salvo cierre casi total.
            if self.t_cierre is None and (not mirando_abajo or ear < self.umbral_duro):
                self.t_cierre = ahora
            return None
        if self.t_cierre is None:
            return None
        dur = ahora - self.t_cierre
        self.t_cierre = None
        self.t_reapertura = ahora
        if dur < CLIC_MIN:
            return ("corto", dur)
        if dur > CLIC_MAX:
            return ("largo", dur)
        return ("clic", dur)


# ================= INTERFAZ =================
class Api:
    """Métodos que JavaScript llama como window.pywebview.api.*"""

    def recalibrar(self):
        recal_pendiente.set()

    # ---- autocompletado ----
    def obtener_sugerencias(self, texto, maximo=4):
        return autocomp.sugerir(texto, maximo)

    def completar_palabra(self, texto, palabra):
        return autocomp.completar(texto, palabra)

    # ---- frases ya dichas ----
    def registrar_frase(self, frase):
        return frases.registrar(frase)

    def frases_recientes(self):
        return frases.recientes()

    # ---- voz ----
    def hablar(self, texto):
        voz.hablar(texto)


def js(window, codigo):
    """Ejecuta JavaScript en la ventana. Si la ventana ya no existe, detiene el programa."""
    try:
        window.evaluate_js(codigo)
    except Exception as e:
        print(f"No se pudo ejecutar JavaScript (¿ventana cerrada?): {e}")
        parar.set()


def mostrar_estado(window, texto):
    js(window, f"estado({json.dumps(texto)})")


def mover(window, d):
    js(window, f"moverFoco({d[0]}, {d[1]})")


def hilo_ojo(window):
    cap = cv2.VideoCapture(CAM_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAM_W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_H)
    if not cap.isOpened():
        mostrar_estado(window, "No se pudo abrir la webcam")
        return

    detector = None
    try:
        detector = crear_detector()
        suav = Suavizador()
        cal = Calibrador()
        est = EstabilizadorDireccion()
        blink = None

        t0 = time.perf_counter()
        d_prev = (0, 0)
        t_paso = 0.0
        frames = 0
        fallos_cam = 0

        parar.wait(1.0)  # tiempo para que la ventana cargue
        js(window, "objetivo(true)")
        mostrar_estado(window, cal.instruccion())

        while not parar.is_set():
            ok, frame = cap.read()
            if not ok:
                # Reintentar unos frames antes de darse por vencido.
                fallos_cam += 1
                if fallos_cam >= 3:
                    mostrar_estado(window, "Error al leer la cámara")
                    break
                time.sleep(0.05)
                continue
            fallos_cam = 0

            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            ahora = time.perf_counter()
            res = detector.detect_for_video(
                mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb),
                int((ahora - t0) * 1000))
            frames += 1

            if recal_pendiente.is_set():
                recal_pendiente.clear()
                cal.reiniciar()
                suav.reiniciar()
                est.reiniciar()
                blink = None
                d_prev = (0, 0)
                js(window, "objetivo(true)")
                mostrar_estado(window, cal.instruccion())

            rx = ry = ear = None
            if res.face_landmarks:
                rx, ry, ear = analizar(res.face_landmarks[0])

            # Calibración guiada: sin movimiento ni parpadeo hasta terminar
            if not cal.terminado():
                paso_previo = cal.paso
                cal.actualizar(rx, ry, ear)
                if cal.terminado():
                    blink = Parpadeo(cal.ref["thr"], cal.ref["thr_duro"])
                    js(window, "objetivo(false)")
                    mostrar_estado(window, "Activo: mirá hacia donde querés mover el foco")
                elif cal.paso != paso_previo:
                    js(window, f"objetivo({'true' if cal.es_centro() else 'false'})")
                    mostrar_estado(window, cal.instruccion())
                continue

            # Señal suavizada y proyección; v_iris distingue parpadeo de mirar abajo
            d = (0, 0)
            h = v = v_iris = None
            sx = sy = None
            if rx is not None:
                sx, sy = suav.actualizar(rx, ry)
                h, v = cal.proyectar(sx, sy, ear)
                v_iris = cal.vertical_iris(sy)
            else:
                suav.reiniciar()

            # Parpadeo para escribir
            ev = blink.actualizar(ear, v_iris, ahora)
            if ev is not None:
                tipo, dur = ev
                if tipo == "clic":
                    js(window, "pulsarFoco()")
                    mostrar_estado(window, f"Tecla escrita ({dur:.2f} s)")
                elif tipo == "largo":
                    mostrar_estado(window, f"Cierre largo ignorado ({dur:.2f} s)")
                elif DEBUG:
                    mostrar_estado(window, f"Parpadeo corto ignorado ({dur:.2f} s)")

            # Dirección: sin parpadeo y pasado el tiempo de gracia
            valido = rx is not None and blink.estable(ahora)
            if valido:
                if abs(h) < 0.2 and abs(v) < 0.2:
                    cal.adaptar(sx, sy, ear)
                d = est.actualizar(direccion(h, v))
            else:
                est.reiniciar()
                d_prev = (0, 0)

            if DEBUG and h is not None and frames % 10 == 0:
                print(f"EAR={ear:.3f} thr={blink.umbral:.3f}/{blink.umbral_duro:.3f} "
                      f"v_iris={v_iris:+.2f}  h={h:+.2f}  v={v:+.2f}  d={d}")

            # Salto de tecla: un paso al cambiar de dirección y luego uno fijo cada PASO_S
            if valido and d != (0, 0):
                if d != d_prev or ahora - t_paso >= PASO_S:
                    mover(window, d)
                    t_paso = ahora
            d_prev = d

    except Exception:
        import traceback
        traceback.print_exc()
        parar.set()
    finally:
        cap.release()
        if detector is not None:
            detector.close()


_hilo = None


def al_iniciar(window):
    global _hilo
    voz.iniciar()
    _hilo = threading.Thread(target=hilo_ojo, args=(window,), daemon=True)
    _hilo.start()


def posicion_ventana():
    """Esquina de la ventana: abajo y centrada en la pantalla."""
    try:
        pantalla = webview.screens[0]
    except Exception:
        return 60, 60
    x = pantalla.x + (pantalla.width - ANCHO) // 2
    y = pantalla.y + pantalla.height - ALTO - 10
    return max(0, x), max(0, y)


def main():
    x, y = posicion_ventana()
    window = webview.create_window(
        TITULO,
        url=RUTA_HTML,
        js_api=Api(),
        x=x, y=y,
        width=ANCHO, height=ALTO,
        min_size=(ANCHO_MIN, ALTO_MIN),
        on_top=True,
        resizable=True,
    )
    webview.start(al_iniciar, window, gui="qt")

    # La ventana se cerró: detener el hilo, la voz y esperar a que libere la cámara
    parar.set()
    voz.detener()
    if _hilo is not None:
        _hilo.join(timeout=5)


if __name__ == "__main__":
    main()
