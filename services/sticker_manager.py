import json
import os


class StickerManager:
    def __init__(self, archivo_json: str = "stickers.json"):
        self.archivo = archivo_json
        self.mapa: dict[str, str] = self._cargar()

    def _cargar(self) -> dict[str, str]:
        if os.path.exists(self.archivo):
            try:
                with open(self.archivo, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def guardar(self):
        with open(self.archivo, "w", encoding="utf-8") as f:
            json.dump(self.mapa, f, indent=4, ensure_ascii=False)

    def obtener_sonido(self, emote_id: str) -> str | None:
        return self.mapa.get(emote_id)

    def asignar_sonido(self, emote_id: str, ruta_audio: str):
        self.mapa[emote_id] = ruta_audio
        self.guardar()