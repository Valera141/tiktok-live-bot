import re
import tkinter as tk
import unicodedata
import emoji
from config import SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, SPOTIFY_REDIRECT_URI
from core.event_bus import EventBus
from core.tiktok_service import TikTokService
from core.command_handler import CommandHandler
from services.tts_service import TTSService
from services.spotify_service import SpotifyService
from services.sticker_manager import StickerManager
from ui.main_window import MainWindow


def limpiar_texto_tts(texto: str, quitar_emojis: bool = True) -> str:
    # 1. Convierte letras decorativas Unicode (ej. 𝓑𝓮𝓽𝓸 -> Beto, 𝑶𝒓𝒍𝒂𝒏𝒅𝒐 -> Orlando) a texto normal
    texto = unicodedata.normalize("NFKD", texto)

    # 2. Quita emojis si la opción está activa
    if quitar_emojis:
        texto = emoji.replace_emoji(texto, replace="")

    # 3. Limpia símbolos decorativos sueltos (ej. 𓄋) dejando letras, números, signos y @
    texto = re.sub(r"[^\w\s@.,!?¿¡áéíóúÁÉÍÓÚñÑüÜ-]", " ", texto)

    # 4. Quita el '@' pegado a las menciones para que el TTS lea directo el nombre ("@Beto" -> "Beto")
    texto = re.sub(r"@(\w+)", r"\1", texto)

    return " ".join(texto.split())


def main():
    bus = EventBus()
    tts = TTSService(on_error=lambda msg: bus.publicar("SISTEMA_LOG", {"mensaje": msg}))
    spotify = SpotifyService(SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, SPOTIFY_REDIRECT_URI)
    comandos = CommandHandler(bus, spotify)
    stickers = StickerManager("stickers.json")
    tiktok = TikTokService(bus)

    root = tk.Tk()
    ventana = MainWindow(root, bus, tiktok, tts, spotify, comandos, stickers)

    def procesar_comentario(datos: dict):
        if comandos.procesar_mensaje(datos):
            return

        if ventana.var_solo_miembros.get() and not datos["es_miembro"]:
            return

        texto = limpiar_texto_tts(datos["texto"], quitar_emojis=ventana.var_ignorar_emojis.get())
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

    root.mainloop()


if __name__ == "__main__":
    main()