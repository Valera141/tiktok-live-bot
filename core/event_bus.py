from collections import defaultdict
from typing import Callable, Any


class EventBus:
    def __init__(self):
        self._suscriptores: dict[str, list[Callable[[dict[str, Any]], None]]] = defaultdict(list)

    def suscribir(self, tipo_evento: str, callback: Callable[[dict[str, Any]], None]):
        """Registra una función que reaccionará cuando ocurra `tipo_evento` (o '*' para todos)."""
        self._suscriptores[tipo_evento].append(callback)

    def publicar(self, tipo_evento: str, datos: dict[str, Any]):
        """Emite un evento hacia todos los módulos suscritos."""
        for callback in self._suscriptores.get(tipo_evento, []):
            callback(datos)
        for callback in self._suscriptores.get("*", []):
            callback({"tipo": tipo_evento, **datos})