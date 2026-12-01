import asyncio
import threading
import time
from collections import deque
import browser_cookie3
from TikTokLive import TikTokLiveClient
from TikTokLive.events import (
    ConnectEvent,
    CommentEvent,
    DisconnectEvent,
    GiftEvent,
    LikeEvent,
    FollowEvent,
    EmoteChatEvent,
)
from TikTokLive.client.errors import UserOfflineError
from config import IDC_DEFAULT, SEGUNDOS_GRACIA_INICIO
from core.event_bus import EventBus


def obtener_cookies_tiktok() -> tuple[str | None, str, str]:
    navegadores = [
        ("Chrome", browser_cookie3.chrome),
        ("Edge", browser_cookie3.edge),
        ("Brave", browser_cookie3.brave),
        ("Opera", browser_cookie3.opera),
        ("Firefox", browser_cookie3.firefox),
    ]
    for nombre, loader in navegadores:
        try:
            jar = loader(domain_name=".tiktok.com")
            cookies = {c.name: c.value for c in jar}
            session_id = cookies.get("sessionid")
            idc = cookies.get("tt-target-idc", IDC_DEFAULT)
            if session_id:
                return session_id, idc, nombre
        except Exception:
            continue
    return None, IDC_DEFAULT, ""


def es_miembro_live(user) -> bool:
    try:
        fans_club = getattr(user, "fans_club", None)
        if fans_club and getattr(fans_club, "data", None) and getattr(fans_club.data, "level", 0) > 0:
            return True
        for badge in getattr(user, "badge_list", []) or []:
            if getattr(badge, "scene_type", 0) in (8, 10, 4):
                return True
        if getattr(user, "is_subscriber", False):
            return True
    except Exception:
        pass
    return False


class TikTokService:
    def __init__(self, bus: EventBus):
        self.bus = bus
        self.client: TikTokLiveClient | None = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self.conectado = False
        self.tiempo_inicio = 0.0
        self.mensajes_recientes = deque(maxlen=30)

    def conectar(self, usuario: str):
        if self.conectado:
            return
        self.conectado = True
        threading.Thread(target=self._run, args=(usuario.lstrip("@"),), daemon=True).start()

    def desconectar(self):
        self.conectado = False
        if self.loop and self.client and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self.client.disconnect(), self.loop)
        self.bus.publicar("SISTEMA_ESTADO", {"conectado": False, "texto": "Desconectado"})

    def _run(self, usuario: str):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.mensajes_recientes.clear()

        session_id, idc, navegador = obtener_cookies_tiktok()
        self.client = TikTokLiveClient(unique_id=usuario)

        if session_id:
            self.client.web.set_session(session_id, idc)
            self.bus.publicar("SISTEMA_LOG", {"mensaje": f"[*] Sesión leída desde {navegador} (IDC: {idc})."})
        else:
            self.bus.publicar("SISTEMA_LOG", {"mensaje": "[!] Sin sesión en navegador. Inicia sesión en tiktok.com."})

        @self.client.on(ConnectEvent)
        async def on_connect(event: ConnectEvent):
            self.tiempo_inicio = time.time()
            self.bus.publicar("SISTEMA_ESTADO", {"conectado": True, "texto": "En Vivo"})
            self.bus.publicar("SISTEMA_LOG", {"mensaje": f"[+] Conectado al Live de @{event.unique_id}"})

        @self.client.on(CommentEvent)
        async def on_comment(event: CommentEvent):
            if time.time() - self.tiempo_inicio < SEGUNDOS_GRACIA_INICIO:
                return

            # Captura stickers/emotes que TikTok envía dentro de CommentEvent
            emotes = getattr(event, "emotes", []) or []
            for item in emotes:
                emote_obj = getattr(item, "emote", item)
                emote_id = str(getattr(emote_obj, "emote_id", ""))
                if emote_id:
                    self.bus.publicar("CHAT_STICKER", {
                        "usuario_id": event.user.unique_id,
                        "nickname": event.user.nickname,
                        "emote_id": emote_id,
                        "es_miembro": es_miembro_live(event.user),
                    })

            if not event.comment or not event.comment.strip():
                return

            clave = f"{event.user.unique_id}:{event.comment}"
            if clave in self.mensajes_recientes:
                return
            self.mensajes_recientes.append(clave)

            self.bus.publicar("CHAT_COMENTARIO", {
                "usuario_id": event.user.unique_id,
                "nickname": event.user.nickname,
                "texto": event.comment,
                "es_miembro": es_miembro_live(event.user),
            })

        @self.client.on(EmoteChatEvent)
        async def on_emote(event: EmoteChatEvent):
            for emote in getattr(event, "emotes", []) or []:
                emote_obj = getattr(emote, "emote", emote)
                emote_id = str(getattr(emote_obj, "emote_id", ""))
                if emote_id:
                    self.bus.publicar("CHAT_STICKER", {
                        "usuario_id": event.user.unique_id,
                        "nickname": event.user.nickname,
                        "emote_id": emote_id,
                        "es_miembro": es_miembro_live(event.user),
                    })

        @self.client.on(GiftEvent)
        async def on_gift(event: GiftEvent):
            if event.gift.streakable and event.streaking:
                return
            self.bus.publicar("LIVE_REGALO", {
                "usuario_id": event.user.unique_id,
                "nickname": event.user.nickname,
                "regalo": event.gift.name,
                "diamantes": event.gift.diamond_count,
                "cantidad": event.repeat_count,
            })

        @self.client.on(FollowEvent)
        async def on_follow(event: FollowEvent):
            self.bus.publicar("LIVE_SEGUIDOR", {
                "usuario_id": event.user.unique_id,
                "nickname": event.user.nickname,
            })

        @self.client.on(LikeEvent)
        async def on_like(event: LikeEvent):
            self.bus.publicar("LIVE_LIKE", {
                "usuario_id": event.user.unique_id,
                "nickname": event.user.nickname,
                "cantidad": event.count,
            })

        @self.client.on(DisconnectEvent)
        async def on_disconnect(event: DisconnectEvent):
            self.bus.publicar("SISTEMA_LOG", {"mensaje": "[-] Desconectado del Live."})
            self.desconectar()

        try:
            self.bus.publicar("SISTEMA_LOG", {"mensaje": f"Intentando conectar a @{usuario}..."})
            self.client.run()
        except UserOfflineError:
            self.bus.publicar("SISTEMA_LOG", {"mensaje": f"[!] @{usuario} no está en vivo en este momento."})
            self.desconectar()
        except Exception as e:
            self.bus.publicar("SISTEMA_LOG", {"mensaje": f"[!] Error: {e}"})
            self.desconectar()