import tkinter as tk
import emoji
from config import SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, SPOTIFY_REDIRECT_URI, STICKERS_SONIDOS
from core.event_bus import EventBus
from core.tiktok_service import TikTokService
from core.command_handler import CommandHandler
from services.tts_service import TTSService
from services.spotify_service import SpotifyService
from ui.main_window import MainWindow


def main():
    bus = EventBus()
    tts = TTSService(on_error=lambda msg: bus.publicar("SISTEMA_LOG", {"mensaje": msg}))
    spotify = SpotifyService(SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, SPOTIFY_REDIRECT_URI)
    comandos = CommandHandler(bus, spotify)
    tiktok = TikTokService(bus)

    root = tk.Tk()
    ventana = MainWindow(root, bus, tiktok, tts)

    def procesar_comentario(datos: dict):
        if comandos.procesar_mensaje(datos):
            return
        if ventana.var_solo_miembros.get() and not datos["es_miembro"]:
            return
        texto = datos["texto"]
        if ventana.var_ignorar_emojis.get():
            texto = " ".join(emoji.replace_emoji(texto, replace="").split())
        if texto:
            tts.encolar_texto(texto)

    def procesar_sticker(datos: dict):
        emote_id = datos["emote_id"]
        ruta_sonido = STICKERS_SONIDOS.get(emote_id)
        if ruta_sonido:
            bus.publicar("SISTEMA_LOG", {"mensaje": f"[🔊 Sticker] {datos['nickname']} activó {ruta_sonido}"})
            tts.reproducir_sonido(ruta_sonido)
        else:
            bus.publicar("SISTEMA_LOG", {"mensaje": f"[Sticker sin sonido] {datos['nickname']} -> ID: {emote_id}"})

    bus.suscribir("CHAT_COMENTARIO", procesar_comentario)
    bus.suscribir("CHAT_STICKER", procesar_sticker)
    root.mainloop()


if __name__ == "__main__":
    main()
