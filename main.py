import re
import unicodedata
import emoji
from config import SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, SPOTIFY_REDIRECT_URI
from core.event_bus import EventBus
from core.tiktok_service import TikTokService
from core.command_handler import CommandHandler
from services.tts_service import TTSService
from services.spotify_service import SpotifyService
from services.sticker_manager import StickerManager
from ui.web_window import WebWindow


def limpiar_texto_tts(texto: str, quitar_emojis: bool = True) -> str:
    texto = unicodedata.normalize("NFKD", texto)
    if quitar_emojis:
        texto = emoji.replace_emoji(texto, replace="")
    texto = re.sub(r"[^\w\s@.,!?¿¡áéíóúÁÉÍÓÚñÑüÜ-]", " ", texto)
    texto = re.sub(r"@(\w+)", r"\1", texto)
    return " ".join(texto.split())


def main():
    bus = EventBus()
    tts = TTSService(on_error=lambda msg: bus.publicar("SISTEMA_LOG", {"mensaje": msg}))
    spotify = SpotifyService(SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, SPOTIFY_REDIRECT_URI)
    comandos = CommandHandler(bus, spotify)
    stickers = StickerManager("stickers.json")
    tiktok = TikTokService(bus)

    app = WebWindow(bus, tiktok, tts, spotify, comandos, stickers)

    def procesar_comentario(datos: dict):
        if comandos.procesar_mensaje(datos):
            return

        filtro_voz = app.filtro_voz
        if filtro_voz == "Solo Super Fans" and not datos.get("es_super_fan", False):
            return
        if filtro_voz == "Miembros y Super Fans" and not datos.get("es_miembro", False):
            return

        texto = limpiar_texto_tts(datos["texto"], quitar_emojis=app.ignorar_emojis)
        if texto:
            tts.encolar_texto(texto)

    def procesar_sticker(datos: dict):
        emote_id = datos["emote_id"]
        ruta_sonido = stickers.obtener_sonido(emote_id)
        if ruta_sonido:
            bus.publicar("SISTEMA_LOG", {"mensaje": f"[🔊 Sticker] {datos['nickname']} activó sonido."})
            tts.reproducir_sonido(ruta_sonido)
        else:
            bus.publicar("SISTEMA_LOG", {"mensaje": f"[Sticker nuevo] {datos['nickname']} -> ID: {emote_id}"})

    bus.suscribir("CHAT_COMENTARIO", procesar_comentario)
    bus.suscribir("CHAT_STICKER", procesar_sticker)

    app.iniciar()


if __name__ == "__main__":
    main()