import os
import queue
import shutil
import subprocess
import threading

VELOCIDAD = 165   # palabras por minuto
VOLUMEN = 1.0


def _elegir_voz(motor):
    """La primera voz en español que haya, o None. Se puede forzar con VOZ_TTS."""
    pedida = os.environ.get("VOZ_TTS", "").lower()
    try:
        voces = motor.getProperty("voices") or []
    except Exception:
        return None
    if pedida:
        for v in voces:
            if pedida in f"{v.id} {v.name}".lower():
                return v
    for v in voces:
        etiqueta = f"{v.id} {v.name}".lower()
        if ("spanish" in etiqueta or "español" in etiqueta
                or "es-" in etiqueta or "es_" in etiqueta):
            return v
    return None


class Voz:
    """Habla el texto escrito en un hilo aparte para no trabar el teclado.
    Usa pyttsx3 si está instalado (SAPI5 en Windows, espeak en Linux); si no,
    espeak-ng/espeak; si no hay nada, imprime el texto para no romper el programa."""

    def __init__(self):
        self.cola = queue.Queue()
        self.hilo = None
        self.parar = threading.Event()

    def iniciar(self):
        if self.hilo is not None and self.hilo.is_alive():
            return
        self.parar.clear()
        self.hilo = threading.Thread(target=self._trabajar, daemon=True)
        self.hilo.start()

    def _motor(self):
        try:
            import pyttsx3
            motor = pyttsx3.init()
            try:
                motor.setProperty("rate", VELOCIDAD)
                motor.setProperty("volume", VOLUMEN)
                voz = _elegir_voz(motor)
                if voz is not None:
                    motor.setProperty("voice", voz.id)
            except Exception:
                pass

            def hablar(texto):
                motor.say(texto)
                motor.runAndWait()

            return hablar
        except Exception:
            pass

        exe = shutil.which("espeak-ng") or shutil.which("espeak")
        if exe:
            def hablar(texto):
                subprocess.run([exe, "-s", "150", texto], check=False,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            return hablar

        return lambda texto: print(f"[voz] {texto}")

    def _trabajar(self):
        # En Windows la voz usa COM: hay que inicializarlo dentro de este hilo.
        com = None
        try:
            import pythoncom
            pythoncom.CoInitialize()
            com = pythoncom
        except Exception:
            pass
        try:
            hablar = self._motor()
            while not self.parar.is_set():
                try:
                    texto = self.cola.get(timeout=0.2)
                except queue.Empty:
                    continue
                if texto is None:
                    break
                try:
                    hablar(texto)
                except Exception as e:
                    print(f"No se pudo hablar el texto: {e}")
        finally:
            if com is not None:
                try:
                    com.CoUninitialize()
                except Exception:
                    pass

    def hablar(self, texto):
        texto = " ".join((texto or "").split())
        if not texto:
            return
        self.iniciar()
        self.cola.put(texto)

    def detener(self):
        self.parar.set()
        self.cola.put(None)
        if self.hilo is not None:
            self.hilo.join(timeout=2)
            self.hilo = None
        self.cola = queue.Queue()  # descartar lo pendiente para un próximo uso
