import bisect
import heapq
import re

from rutas import recurso

RUTA_DICCIONARIO = recurso("es_50k.txt")

# Lista base de palabras frecuentes en español. Se usa para sugerir mientras
# la persona todavía no escribió mucho y el historial aprende lo que usa.
PALABRAS_BASE = """
a al algo algunos ante antes aquí así aún auto ahora
bien bajo bastante beber bueno buscar
cada casi cambiar casa centro cerrar ciudad como comer completo con contar
creo cuál cuándo cómo qué quien
dar de decir dejó del desde donde dos
el ella ellos en entender entonces entre era es esa ese eso esta este esto
estar estoy familia falta favor fin frente fuera
gente grande gracias gusta
haber hablar hace hacer hasta hay hoy
igual importante ir
junto
la lado largo leer lo los luego lugar
mal más mañana me mejor menos mi mientras mirar mismo mucho muy
nada necesito ni no nos nosotros nuevo nunca
o ojo ok otra otro
palabra para pero poco poder por porque puede puedo punto
que quiero
razón recalibrar
saber se sea seguir ser si sí siempre sin sobre solo son soy su
tal también te tengo tiempo tiene todo tomar trabajo
un una uno usted
va vamos ver vez voz voy
y ya yo
""".split()

# El orden de la lista define la prioridad cuando dos palabras tienen el mismo uso.
_PRIORIDAD = {palabra: i for i, palabra in enumerate(PALABRAS_BASE)}

# Solo se quitan los acentos de las vocales: la ñ se mantiene como letra distinta.
_ACENTOS = str.maketrans("áéíóúüÁÉÍÓÚÜ", "aeiouuAEIOUU")


def _normalizar(texto):
    return (texto or "").translate(_ACENTOS).lower()


def _palabras_dichas(texto):
    """Palabras completas ya escritas. La última no cuenta si se está escribiendo:
    así 'cas' todavía puede sugerir 'casa'."""
    palabras = re.findall(r"[a-z0-9ñ]+", _normalizar(texto))
    if texto and not texto[-1].isspace():
        palabras = palabras[:-1]
    return set(palabras)


def _cargar_diccionario(ruta):
    """Lee un archivo de 'palabra frecuencia' por línea (como es_50k.txt)."""
    palabras = {}
    try:
        with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
            for linea in f:
                partes = linea.split()
                if not partes:
                    continue
                palabra = partes[0].lower()
                if len(palabra) < 2 or not palabra.isalpha():
                    continue
                try:
                    frecuencia = int(partes[1]) if len(partes) > 1 else 0
                except ValueError:
                    frecuencia = 0
                if frecuencia > palabras.get(palabra, -1):
                    palabras[palabra] = frecuencia
    except OSError:
        pass
    return palabras


class Autocompletado:
    """Sugiere palabras según lo escrito, combinando un diccionario de español
    (palabra y frecuencia) con una lista base de palabras frecuentes."""

    def __init__(self, ruta_diccionario=None):
        self.diccionario = _cargar_diccionario(ruta_diccionario or RUTA_DICCIONARIO)
        self._palabras = frozenset(PALABRAS_BASE) | frozenset(self.diccionario)
        self._normal = {p: _normalizar(p) for p in self._palabras}
        # Lista ordenada por forma normalizada para buscar prefijos con bisect.
        self._ordenado = sorted((n, p) for p, n in self._normal.items())
        self._normas = [n for n, _ in self._ordenado]
        # Sin palabra en curso solo hacen falta las más frecuentes (evita ordenar 50k).
        self._frecuentes = heapq.nsmallest(
            200, self._palabras,
            key=lambda p: (-self.diccionario.get(p, 0), _PRIORIDAD.get(p, 9999), p))

    def _token(self, texto):
        """Último tramo escrito y su núcleo sin puntuación: (inicio, núcleo, sufijo)."""
        m = re.search(r"([^\s]*)$", texto or "")
        token = m.group(1)
        nucleo = token.rstrip(".,;:!?)]}\"'")
        sufijo = token[len(nucleo):]
        return m.start(), nucleo, sufijo

    def sugerir(self, texto, maximo=4):
        _, nucleo, _ = self._token(texto)
        prefijo = _normalizar(nucleo)

        if prefijo:
            i = bisect.bisect_left(self._normas, prefijo)
            j = bisect.bisect_left(self._normas, prefijo + "\U0010ffff", i)
            nucleo_lower = nucleo.lower()
            lista = [p for _, p in self._ordenado[i:j] if p != nucleo_lower]
        else:
            # Sin palabra en curso: las palabras más frecuentes.
            lista = [p for p in self._frecuentes if len(p) >= 2]

        # Solo sugerencias: no repetir palabras que ya se escribieron antes.
        dichas = _palabras_dichas(texto)
        return heapq.nsmallest(
            maximo, (p for p in lista if _normalizar(p) not in dichas),
            key=lambda p: (-self.diccionario.get(p, 0), _PRIORIDAD.get(p, 9999), p))

    def completar(self, texto, palabra):
        """Reemplaza la palabra en curso (sin tocar la puntuación final)."""
        texto = texto or ""
        inicio, _, sufijo = self._token(texto)
        return texto[:inicio] + palabra + sufijo
