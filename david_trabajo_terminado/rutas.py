import os
import shutil
import sys

CARPETA = os.path.dirname(os.path.abspath(__file__))


def recurso(nombre):
    """Archivo incluido en el paquete (HTML, modelo, diccionario): solo lectura."""
    return os.path.join(getattr(sys, "_MEIPASS", CARPETA), nombre)


def _carpeta_datos():
    # Empaquetado: los JSON van a una carpeta escribible del usuario.
    if getattr(sys, "frozen", False):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "TecladoOcular")
    return CARPETA


def dato(nombre):
    """Archivo de datos que se lee y escribe (historial, frases)."""
    carpeta = _carpeta_datos()
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, nombre)
    origen = recurso(nombre)
    if (not os.path.exists(ruta) and os.path.exists(origen)
            and os.path.abspath(origen) != os.path.abspath(ruta)):
        # Primer arranque del .exe: heredar lo que ya había junto al programa.
        try:
            shutil.copyfile(origen, ruta)
        except OSError:
            pass
    return ruta
