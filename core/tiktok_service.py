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


def extraer_avatar(user) -> str:
    try:
        for campo in ("avatar_thumb", "avatar_medium", "avatar_large"):
            avatar = getattr(user, campo, None)
            urls = getattr(avatar, "url_list", None)
            if urls and len(urls) > 0:
                return str(urls[0])
    except Exception:
        pass
    return ""


def extraer_info_usuario(user) -> dict:
    es_super_fan = False
    es_miembro_club = False
    nivel_miembro = 0
    nivel_donador = 0

    try:
        if getattr(user, "is_subscriber", False):
            es_super_fan = True

        sub_info = getattr(user, "subscribe_info", None)
        if sub_info and getattr(sub_info, "is_subscribed", False):
            es_super_fan = True

        fans_club = getattr(user, "fans_club", None)
        if fans_club and getattr(fans_club, "data", None):
            nivel_miembro = int(getattr(fans_club.data, "level", 0) or 0)
            if nivel_miembro > 0:
                es_miembro_club = True

        pay_grade = getattr(user, "pay_grade", None)
        if pay_grade:
            nivel_donador = int(getattr(pay_grade, "level", 0) or 0)

        for badge in getattr(user, "badge_list", []) or []:
            scene = getattr(badge, "scene_type", 0)
            if scene in (4, 7):
                es_super_fan = True
            elif scene in (8, 10):
                es_miembro_club = True
                if nivel_miembro == 0:
                    nivel_miembro = int(getattr(badge, "level", 0) or 0)
            elif scene == 1 and nivel_donador == 0:
                nivel_donador = int(getattr(badge, "level", 0) or 0)

            texto_badge = str(getattr(badge, "text", "") or getattr(badge, "name", "")).lower()
            if "super" in texto_badge or "sub" in texto_badge:
                es_super_fan = True
    except Exception:
        pass

    return {
        "es_super_fan": es_super_fan,
        "es_miembro": es_super_fan or es_miembro_club,
        "nivel_miembro": nivel_miembro,
        "nivel_donador": nivel_donador,
        "avatar": extraer_avatar(user),
    }


class TikTokService:
    def __init__(self, bus: EventBus):
        self.bus = bus
        self.client: TikTokLiveClient | None = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self.conectado = False
        self._sesion_token = 0
        self.tiempo_inicio = 0.0
        self.mensajes_recientes = deque(maxlen=30)
        self._niveles_usuarios: dict[str, dict[str, int]] = {}

    def conectar(self, usuario: str):
        if self.conectado:
            return
        self.conectado = True
        self._sesion_token += 1
        token_actual = self._sesion_token
        threading.Thread(target=self._run, args=(usuario.lstrip("@"), token_actual), daemon=True).start()

    def desconectar(self):
        if not self.conectado and not self.client:
            return

        self.conectado = False
        self._sesion_token += 1
        self.bus.publicar("SISTEMA_LOG", {"mensaje": "[*] Desconectando del Live..."})

        cliente_a_cerrar = self.client
        loop_a_cerrar = self.loop
        self.client = None

        if loop_a_cerrar and cliente_a_cerrar and loop_a_cerrar.is_running():
            asyncio.run_coroutine_threadsafe(self._cerrar_cliente(cliente_a_cerrar), loop_a_cerrar)

        self.bus.publicar("SISTEMA_ESTADO", {
            "conectado": False,
            "texto": "Desconectado",
            "avatar": "",
            "nickname": "",
            "unique_id": "",
        })

    async def _cerrar_cliente(self, client: TikTokLiveClient):
        try:
            await client.disconnect()
        except Exception:
            pass

    def _verificar_subida_nivel(self, user, info: dict):
        uid = getattr(user, "unique_id", "")
        if not uid:
            return

        previo = self._niveles_usuarios.get(uid)
        nuevo_m = info["nivel_miembro"]
        nuevo_d = info["nivel_donador"]

        if previo is None:
            self._niveles_usuarios[uid] = {"miembro": nuevo_m, "donador": nuevo_d}
            return

        if nuevo_m > previo["miembro"] and nuevo_m > 0:
            self.bus.publicar("LIVE_NIVEL", {
                "usuario_id": uid,
                "nickname": user.nickname,
                "tipo_nivel": "Miembro",
                "nivel_anterior": previo["miembro"],
                "nivel_nuevo": nuevo_m,
                "avatar": info.get("avatar", ""),
            })
            previo["miembro"] = nuevo_m

        if nuevo_d > previo["donador"] and nuevo_d > 0:
            self.bus.publicar("LIVE_NIVEL", {
                "usuario_id": uid,
                "nickname": user.nickname,
                "tipo_nivel": "Donador",
                "nivel_anterior": previo["donador"],
                "nivel_nuevo": nuevo_d,
                "avatar": info.get("avatar", ""),
            })
            previo["donador"] = nuevo_d

    def _run(self, usuario: str, token: int):
        loop = asyncio.new_event_loop()
        self.loop = loop
        asyncio.set_event_loop(loop)
        self.mensajes_recientes.clear()
        self._niveles_usuarios.clear()

        session_id, idc, navegador = obtener_cookies_tiktok()
        client = TikTokLiveClient(unique_id=usuario)
        self.client = client

        if session_id:
            client.web.set_session(session_id, idc)
            self.bus.publicar("SISTEMA_LOG", {"mensaje": f"[*] Sesión leída desde {navegador} (IDC: {idc})."})
        else:
            self.bus.publicar("SISTEMA_LOG", {"mensaje": "[!] Sin sesión en navegador. Inicia sesión en tiktok.com."})

        @client.on(ConnectEvent)
        async def on_connect(event: ConnectEvent):
            if not self.conectado or token != self._sesion_token:
                await self._cerrar_cliente(client)
                return
            self.tiempo_inicio = time.time()

            avatar_host = ""
            nickname_host = usuario

            try:
                room_info = getattr(client, "room_info", None)
                if not room_info and hasattr(client.web, "fetch_room_info"):
                    try:
                        room_info = await client.web.fetch_room_info()
                    except Exception:
                        room_info = {}

                owner = (
                    (room_info or {}).get("owner", {})
                    if isinstance(room_info, dict)
                    else getattr(room_info, "owner", None)
                )

                if isinstance(owner, dict):
                    nickname_host = owner.get("nickname") or nickname_host
                    for campo in ("avatar_thumb", "avatar_medium", "avatar_large"):
                        urls = owner.get(campo, {}).get("url_list", [])
                        if urls:
                            avatar_host = str(urls[0])
                            break
                elif owner is not None:
                    nickname_host = getattr(owner, "nickname", None) or nickname_host
                    avatar_host = extraer_avatar(owner)

                if not avatar_host and hasattr(event, "user") and event.user:
                    avatar_host = extraer_avatar(event.user)
                    nickname_host = getattr(event.user, "nickname", None) or nickname_host
            except Exception:
                pass

            self.bus.publicar("SISTEMA_ESTADO", {
                "conectado": True,
                "texto": "En Vivo",
                "avatar": avatar_host,
                "nickname": nickname_host,
                "unique_id": event.unique_id or usuario,
            })
            self.bus.publicar("SISTEMA_LOG", {"mensaje": f"[+] Conectado al Live de @{event.unique_id or usuario}"})

        @client.on(CommentEvent)
        async def on_comment(event: CommentEvent):
            if not self.conectado or token != self._sesion_token:
                return
            if time.time() - self.tiempo_inicio < SEGUNDOS_GRACIA_INICIO:
                return

            info = extraer_info_usuario(event.user)
            self._verificar_subida_nivel(event.user, info)

            emotes = getattr(event, "emotes", []) or []
            for item in emotes:
                emote_obj = getattr(item, "emote", item)
                emote_id = str(getattr(emote_obj, "emote_id", ""))
                if emote_id:
                    self.bus.publicar("CHAT_STICKER", {
                        "usuario_id": event.user.unique_id,
                        "nickname": event.user.nickname,
                        "emote_id": emote_id,
                        **info,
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
                **info,
            })

        @client.on(EmoteChatEvent)
        async def on_emote(event: EmoteChatEvent):
            if not self.conectado or token != self._sesion_token:
                return
            info = extraer_info_usuario(event.user)
            self._verificar_subida_nivel(event.user, info)
            for emote in getattr(event, "emotes", []) or []:
                emote_obj = getattr(emote, "emote", emote)
                emote_id = str(getattr(emote_obj, "emote_id", ""))
                if emote_id:
                    self.bus.publicar("CHAT_STICKER", {
                        "usuario_id": event.user.unique_id,
                        "nickname": event.user.nickname,
                        "emote_id": emote_id,
                        **info,
                    })

        @client.on(GiftEvent)
        async def on_gift(event: GiftEvent):
            if not self.conectado or token != self._sesion_token:
                return
            if event.gift.streakable and event.streaking:
                return
            info = extraer_info_usuario(event.user)
            self._verificar_subida_nivel(event.user, info)
            self.bus.publicar("LIVE_REGALO", {
                "usuario_id": event.user.unique_id,
                "nickname": event.user.nickname,
                "regalo": event.gift.name,
                "diamantes": event.gift.diamond_count,
                "cantidad": event.repeat_count,
                "avatar": info.get("avatar", ""),
            })

        @client.on(FollowEvent)
        async def on_follow(event: FollowEvent):
            if not self.conectado or token != self._sesion_token:
                return
            self.bus.publicar("LIVE_SEGUIDOR", {
                "usuario_id": event.user.unique_id,
                "nickname": event.user.nickname,
                "avatar": extraer_avatar(event.user),
            })

        @client.on(LikeEvent)
        async def on_like(event: LikeEvent):
            if not self.conectado or token != self._sesion_token:
                return
            info = extraer_info_usuario(event.user)
            self._verificar_subida_nivel(event.user, info)
            self.bus.publicar("LIVE_LIKE", {
                "usuario_id": event.user.unique_id,
                "nickname": event.user.nickname,
                "cantidad": event.count,
            })

        @client.on(DisconnectEvent)
        async def on_disconnect(event: DisconnectEvent):
            if token == self._sesion_token:
                self.conectado = False
                self.client = None
                self.bus.publicar("SISTEMA_LOG", {"mensaje": "[-] Desconectado del Live."})
                self.bus.publicar("SISTEMA_ESTADO", {
                    "conectado": False,
                    "texto": "Desconectado",
                    "avatar": "",
                    "nickname": "",
                    "unique_id": "",
                })

        try:
            self.bus.publicar("SISTEMA_LOG", {"mensaje": f"Intentando conectar a @{usuario}..."})
            client.run()
        except UserOfflineError:
            if token == self._sesion_token:
                self.bus.publicar("SISTEMA_LOG", {"mensaje": f"[!] @{usuario} no está en vivo en este momento."})
                self.conectado = False
                self.client = None
                self.bus.publicar("SISTEMA_ESTADO", {
                    "conectado": False,
                    "texto": "Desconectado",
                    "avatar": "",
                    "nickname": "",
                    "unique_id": "",
                })
        except Exception as e:
            if token == self._sesion_token and self.conectado:
                self.bus.publicar("SISTEMA_LOG", {"mensaje": f"[!] Error: {e}"})
                self.conectado = False
                self.client = None
                self.bus.publicar("SISTEMA_ESTADO", {
                    "conectado": False,
                    "texto": "Desconectado",
                    "avatar": "",
                    "nickname": "",
                    "unique_id": "",
                })