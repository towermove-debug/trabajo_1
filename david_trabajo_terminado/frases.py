import json
import threading

from rutas import dato

RUTA_FRASES = dato("frases.json")


class Frases:
    """Guarda las frases ya escritas: las más usadas y un historial de las
    más recientes, para las filas de accesos rápidos del teclado."""

    def __init__(self, ruta=None, maximo=7, max_historial=20):
        self.ruta = ruta or RUTA_FRASES
        self.maximo = maximo
        self.max_historial = max_historial
        self._candado = threading.Lock()
        self.contador, self.historial = self._cargar()

    def _cargar(self):
        try:
            with open(self.ruta, "r", encoding="utf-8") as f:
                datos = json.load(f)
        except (FileNotFoundError, ValueError, TypeError, OSError):
            return {}, []
        if not isinstance(datos, dict):
            return {}, []

        if "frecuencia" in datos or "recientes" in datos:
            contador = datos.get("frecuencia", {})
            historial = datos.get("recientes", [])
        else:
            contador, historial = datos, []   # formato viejo: solo contador

        try:
            contador = {str(k): int(v) for k, v in contador.items() if int(v) > 0}
        except (ValueError, TypeError, AttributeError):
            contador = {}
        if not isinstance(historial, list):
            historial = []
        historial = [str(x) for x in historial if isinstance(x, str)][:self.max_historial]
        return contador, historial

    def _guardar(self):
        try:
            with open(self.ruta, "w", encoding="utf-8") as f:
                json.dump({"frecuencia": self.contador, "recientes": self.historial},
                          f, ensure_ascii=False, indent=1)
        except OSError as e:
            print(f"No se pudo guardar las frases: {e}")

    def registrar(self, frase):
        frase = " ".join((frase or "").split())
        if frase:
            with self._candado:
                self.contador[frase] = self.contador.get(frase, 0) + 1
                # La más reciente primero, sin repetir y con tope.
                if frase in self.historial:
                    self.historial.remove(frase)
                self.historial.insert(0, frase)
                del self.historial[self.max_historial:]
                self._guardar()
        return self.frecuentes()

    def frecuentes(self):
        with self._candado:
            items = list(self.contador.items())
        # sorted es estable: a igual cantidad se mantiene el orden de uso.
        items.sort(key=lambda kv: -kv[1])
        return [frase for frase, _ in items[:self.maximo]]

    def recientes(self):
        with self._candado:
            return list(self.historial[:self.maximo])
