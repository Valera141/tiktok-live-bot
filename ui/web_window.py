import json
import os
import threading
import webview
from config import USUARIO_DEFAULT, VOCES_DISPONIBLES
from core.event_bus import EventBus
from core.tiktok_service import TikTokService
from core.command_handler import CommandHandler
from services.tts_service import TTSService
from services.spotify_service import SpotifyService
from services.sticker_manager import StickerManager


def _extraer_pitches_default() -> dict[str, int]:
    mapa: dict[str, int] = {}
    for nombre, val in VOCES_DISPONIBLES.items():
        if isinstance(val, tuple) and len(val) > 1:
            raw = str(val[1]).lower().replace("hz", "").strip()
            try:
                mapa[nombre] = int(raw)
            except ValueError:
                mapa[nombre] = 0
        else:
            mapa[nombre] = 0
    return mapa


class BotBridgeAPI:
    def __init__(
        self,
        bus: EventBus,
        tiktok: TikTokService,
        tts: TTSService,
        spotify: SpotifyService,
        comandos: CommandHandler,
        stickers: StickerManager,
        on_filtro_voz_change,
        on_ignorar_emojis_change,
        emitir_js_fn,
        abrir_dialogo_fn,
    ):
        self._bus = bus
        self._tiktok = tiktok
        self._tts = tts
        self._spotify = spotify
        self._comandos = comandos
        self._stickers = stickers
        self._on_filtro_voz_change = on_filtro_voz_change
        self._on_ignorar_emojis_change = on_ignorar_emojis_change
        self._emitir_js = emitir_js_fn
        self._abrir_dialogo = abrir_dialogo_fn
        self._ultimo_sticker_id: str | None = None

    def set_ultimo_sticker(self, emote_id: str):
        self._ultimo_sticker_id = emote_id

    def conectar_live(self, usuario: str):
        self._tiktok.conectar(usuario)

    def desconectar_live(self):
        self._tiktok.desconectar()

    def configurar_tts(self, voz: str, velocidad: int, pitch: int, volumen: int, activo: bool):
        self._tts.configurar(
            nombre_voz=voz,
            velocidad=int(velocidad),
            pitch=int(pitch),
            volumen=int(volumen),
            activo=bool(activo),
        )

    def set_ignorar_emojis(self, ignorar: bool):
        self._on_ignorar_emojis_change(bool(ignorar))

    def probar_voz(self):
        self._tts.encolar_texto("Hola, así suena la voz seleccionada para el directo.")
        self._bus.publicar("SISTEMA_LOG", {"mensaje": "[🔊 Prueba] Reproduciendo muestra de voz..."})

    def vaciar_cola(self):
        self._tts.vaciar_cola()
        self._bus.publicar("SISTEMA_LOG", {"mensaje": "[*] Cola de voz silenciada y vaciada."})

    def set_filtro_voz(self, valor: str):
        self._on_filtro_voz_change(valor)

    def set_filtro_musica(self, seleccion: str):
        if seleccion == "Solo Super Fans":
            self._comandos.permiso_musica = "superfans"
        elif seleccion == "Miembros y Super Fans":
            self._comandos.permiso_musica = "miembros"
        else:
            self._comandos.permiso_musica = "todos"

    def saltar_cancion(self):
        _, msg = self._spotify.saltar_cancion()
        self._bus.publicar("SISTEMA_LOG", {"mensaje": f"[🎵 Spotify] {msg}"})

    def obtener_credenciales_spotify(self) -> dict:
        return {
            "client_id": self._spotify.client_id,
            "client_secret": self._spotify.client_secret,
        }

    def guardar_y_conectar_spotify(self, client_id: str, client_secret: str):
        self._spotify.guardar_config(client_id, client_secret)
        self._bus.publicar("SISTEMA_LOG", {"mensaje": "[🎵 Spotify] Abriendo navegador para autorizar cuenta..."})

        def _worker():
            ok, msg = self._spotify.conectar(abrir_navegador=True, forzar_nueva_cuenta=True)
            self._bus.publicar("SISTEMA_LOG", {"mensaje": f"[🎵 Spotify] {msg}"})
            self._emitir_js({
                "tipo": "SPOTIFY_ESTADO",
                "habilitado": ok,
                "usuario": self._spotify.usuario_conectado,
            })

        threading.Thread(target=_worker, daemon=True).start()

    def desvincular_spotify(self):
        self._spotify.desvincular()
        self._bus.publicar("SISTEMA_LOG", {"mensaje": "[🎵 Spotify] Sesión cerrada y desvinculada."})
        self._emitir_js({"tipo": "SPOTIFY_ESTADO", "habilitado": False, "usuario": ""})

    def asignar_sticker(self):
        if not self._ultimo_sticker_id:
            self._bus.publicar("SISTEMA_LOG", {"mensaje": "[!] Primero pide que manden un sticker en el chat para detectar su ID."})
            return
        rutas = self._abrir_dialogo()
        if rutas and len(rutas) > 0:
            ruta = rutas[0]
            self._stickers.asignar_sonido(self._ultimo_sticker_id, ruta)
            self._bus.publicar("SISTEMA_LOG", {"mensaje": f"[✅ Sticker] ID {self._ultimo_sticker_id} vinculado a: {ruta}"})


class WebWindow:
    def __init__(
        self,
        bus: EventBus,
        tiktok: TikTokService,
        tts: TTSService,
        spotify: SpotifyService,
        comandos: CommandHandler,
        stickers: StickerManager,
    ):
        self.bus = bus
        self.filtro_voz = "Todos"
        self.ignorar_emojis = True
        self._spotify = spotify
        self._window: webview.Window | None = None

        self.api = BotBridgeAPI(
            bus=bus,
            tiktok=tiktok,
            tts=tts,
            spotify=spotify,
            comandos=comandos,
            stickers=stickers,
            on_filtro_voz_change=self._set_filtro_voz,
            on_ignorar_emojis_change=self._set_ignorar_emojis,
            emitir_js_fn=self._emitir_evento_js,
            abrir_dialogo_fn=self._abrir_dialogo_audio,
        )

        ruta_html = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "web", "index.html"))
        self._window = webview.create_window(
            title="TikTok Live Studio — Liquid Glass",
            url=f"file:///{ruta_html.replace(os.sep, '/')}",
            js_api=self.api,
            width=1260,
            height=840,
            min_size=(1020, 720),
            background_color="#0c0a09",
        )
        self.bus.suscribir("*", self._on_bus_event)

    def _set_filtro_voz(self, valor: str):
        self.filtro_voz = valor

    def _set_ignorar_emojis(self, valor: bool):
        self.ignorar_emojis = valor

    def _abrir_dialogo_audio(self):
        if not self._window:
            return None
        return self._window.create_file_dialog(
            webview.FileDialog.OPEN,
            allow_multiple=False,
            file_types=("Archivos de audio (*.mp3;*.wav;*.ogg)", "Todos los archivos (*.*)"),
        )

    def _emitir_evento_js(self, datos: dict):
        if not self._window:
            return
        try:
            payload = json.dumps(datos, ensure_ascii=False)
            self._window.evaluate_js(f"window.pushBotEvent({payload})")
        except Exception:
            pass

    def _on_bus_event(self, datos: dict):
        if datos.get("tipo") == "CHAT_STICKER" and datos.get("emote_id"):
            self.api.set_ultimo_sticker(datos["emote_id"])
        self._emitir_evento_js(datos)

    def iniciar(self):
        def _al_cargar():
            if not self._window:
                return
            init_data = json.dumps({
                "usuarioDefault": USUARIO_DEFAULT,
                "voces": list(VOCES_DISPONIBLES.keys()),
                "pitchesPorVoz": _extraer_pitches_default(),
                "spotify": {
                    "habilitado": self._spotify.habilitado,
                    "usuario": self._spotify.usuario_conectado,
                },
            }, ensure_ascii=False)
            self._window.evaluate_js(f"window.initBotUI({init_data})")

        self._window.events.loaded += _al_cargar
        webview.start(debug=False)