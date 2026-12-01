import asyncio
import io
import os
import threading
import time
from collections import deque
import tkinter as tk
from tkinter import ttk, scrolledtext
import browser_cookie3
import edge_tts
import pygame
import emoji
from TikTokLive import TikTokLiveClient
from TikTokLive.events import ConnectEvent, CommentEvent, DisconnectEvent
from TikTokLive.client.errors import UserOfflineError

os.environ["WHITELIST_AUTHENTICATED_SESSION_ID_HOST"] = "api.eulerstream.com"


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
            idc = cookies.get("tt-target-idc", "alisg")
            if session_id:
                return session_id, idc, nombre
        except Exception:
            continue
    return None, "alisg", ""


class TikTokBotGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("TikTok Live TTS Bot - @orlando24lv")
        self.root.geometry("620x520")
        self.root.configure(bg="#121212")

        self.client = None
        self.loop = None
        self.cola_comentarios = None
        self.conectado = False
        self.tiempo_inicio = 0.0
        self.mensajes_recientes = deque(maxlen=30)

        self.voces = {
            "Jorge (México - Hombre)": "es-MX-JorgeNeural",
            "Dalia (México - Mujer)": "es-MX-DaliaNeural",
            "Álvaro (España - Hombre)": "es-ES-AlvaroNeural",
            "Elvira (España - Mujer)": "es-ES-ElviraNeural",
        }

        pygame.mixer.init()
        self._construir_ui()

    def _construir_ui(self):
        estilo = ttk.Style()
        estilo.theme_use("clam")
        estilo.configure("TFrame", background="#121212")
        estilo.configure("TLabel", background="#121212", foreground="#EAEAEA", font=("Segoe UI", 10))
        estilo.configure("TCheckbutton", background="#121212", foreground="#EAEAEA", font=("Segoe UI", 10))
        estilo.configure("TButton", font=("Segoe UI", 10, "bold"))

        # --- Panel superior: Conexión ---
        frame_top = ttk.Frame(self.root, padding=(12, 12, 12, 6))
        frame_top.pack(fill="x")

        ttk.Label(frame_top, text="Usuario Live:").pack(side="left", padx=(0, 6))
        self.var_usuario = tk.StringVar(value="@orlando24lv")
        self.entry_usuario = ttk.Entry(frame_top, textvariable=self.var_usuario, width=22, font=("Segoe UI", 10))
        self.entry_usuario.pack(side="left", padx=(0, 10))

        self.btn_conectar = tk.Button(
            frame_top,
            text="Conectar",
            bg="#FE2C55",
            fg="white",
            activebackground="#D91E43",
            activeforeground="white",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            padx=14,
            pady=3,
            command=self.toggle_conexion,
        )
        self.btn_conectar.pack(side="left")

        self.lbl_estado = tk.Label(
            frame_top, text="● Desconectado", bg="#121212", fg="#888888", font=("Segoe UI", 9, "bold")
        )
        self.lbl_estado.pack(side="right")

        # --- Panel medio: Configuración de voz ---
        frame_cfg = ttk.Frame(self.root, padding=(12, 4))
        frame_cfg.pack(fill="x")

        ttk.Label(frame_cfg, text="Voz:").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=4)
        self.var_voz = tk.StringVar(value="Jorge (México - Hombre)")
        combo_voz = ttk.Combobox(
            frame_cfg, textvariable=self.var_voz, values=list(self.voces.keys()), state="readonly", width=25
        )
        combo_voz.grid(row=0, column=1, sticky="w", pady=4)

        ttk.Label(frame_cfg, text="Velocidad:").grid(row=0, column=2, sticky="w", padx=(16, 6), pady=4)
        self.var_velocidad = tk.IntVar(value=15)
        scale_vel = tk.Scale(
            frame_cfg,
            from_=0,
            to=35,
            orient="horizontal",
            variable=self.var_velocidad,
            bg="#121212",
            fg="#EAEAEA",
            highlightthickness=0,
            troughcolor="#2A2A2A",
            length=120,
        )
        scale_vel.grid(row=0, column=3, sticky="w")

        # --- Opciones rápidas ---
        frame_opts = ttk.Frame(self.root, padding=(12, 6))
        frame_opts.pack(fill="x")

        self.var_tts_activo = tk.BooleanVar(value=True)
        ttk.Checkbutton(frame_opts, text="Leer voz", variable=self.var_tts_activo).pack(
            side="left", padx=(0, 12)
        )

        self.var_ignorar_emojis = tk.BooleanVar(value=True)
        ttk.Checkbutton(frame_opts, text="Ignorar emojis", variable=self.var_ignorar_emojis).pack(
            side="left", padx=(0, 12)
        )

        self.var_solo_miembros = tk.BooleanVar(value=False)
        ttk.Checkbutton(frame_opts, text="Solo miembros (Quiéreme)", variable=self.var_solo_miembros).pack(
            side="left"
        )

        btn_limpiar_cola = tk.Button(
            frame_opts,
            text="Vaciar cola",
            bg="#2A2A2A",
            fg="#EAEAEA",
            relief="flat",
            font=("Segoe UI", 9),
            padx=10,
            command=self.vaciar_cola,
        )
        btn_limpiar_cola.pack(side="right")

        # --- Área de registro de comentarios ---
        frame_log = ttk.Frame(self.root, padding=12)
        frame_log.pack(fill="both", expand=True)

        self.txt_log = scrolledtext.ScrolledText(
            frame_log,
            bg="#1E1E1E",
            fg="#F1F1F1",
            insertbackground="white",
            font=("Consolas", 10),
            relief="flat",
            state="disabled",
            wrap="word",
        )
        self.txt_log.pack(fill="both", expand=True)

    def _es_miembro_live(self, user) -> bool:
        try:
            fans_club = getattr(user, "fans_club", None)
            if fans_club and getattr(fans_club, "data", None):
                if getattr(fans_club.data, "level", 0) > 0:
                    return True

            badges = getattr(user, "badge_list", []) or []
            for badge in badges:
                scene_type = getattr(badge, "scene_type", 0)
                if scene_type in (8, 10, 4):
                    return True

            if getattr(user, "is_subscriber", False):
                return True
        except Exception:
            pass
        return False

    def log(self, mensaje: str):
        def _append():
            self.txt_log.configure(state="normal")
            self.txt_log.insert("end", mensaje + "\n")
            self.txt_log.see("end")
            self.txt_log.configure(state="disabled")

        self.root.after(0, _append)

    def actualizar_estado(self, texto: str, color: str):
        self.root.after(0, lambda: self.lbl_estado.configure(text=texto, fg=color))

    def vaciar_cola(self):
        if self.loop and self.cola_comentarios:
            def _clear():
                while not self.cola_comentarios.empty():
                    try:
                        self.cola_comentarios.get_nowait()
                        self.cola_comentarios.task_done()
                    except asyncio.QueueEmpty:
                        break
                self.log("[*] Cola de voz vaciada.")

            self.loop.call_soon_threadsafe(_clear)

    def toggle_conexion(self):
        if not self.conectado:
            usuario = self.var_usuario.get().strip()
            if not usuario:
                self.log("[!] Escribe un nombre de usuario.")
                return
            self.conectado = True
            self.btn_conectar.configure(text="Desconectar", bg="#444444")
            self.entry_usuario.configure(state="disabled")
            self.actualizar_estado("● Conectando...", "#FFA500")
            threading.Thread(target=self._iniciar_hilo_bot, args=(usuario,), daemon=True).start()
        else:
            self.desconectar()

    def desconectar(self):
        self.conectado = False
        if self.loop and self.client and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self.client.disconnect(), self.loop)
        self.root.after(0, lambda: self.btn_conectar.configure(text="Conectar", bg="#FE2C55"))
        self.root.after(0, lambda: self.entry_usuario.configure(state="normal"))
        self.actualizar_estado("● Desconectado", "#888888")

    def _iniciar_hilo_bot(self, usuario: str):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)

        usuario_limpio = usuario.lstrip("@")
        self.mensajes_recientes.clear()

        session_id, idc, navegador = obtener_cookies_tiktok()
        self.client = TikTokLiveClient(unique_id=usuario_limpio)

        if session_id:
            self.client.web.set_session(session_id, idc)
            self.log(f"[*] Sesión leída desde {navegador} (IDC: {idc}).")
        else:
            self.log("[!] No se encontró sesión en ningún navegador. Inicia sesión en tiktok.com.")

        @self.client.on(ConnectEvent)
        async def on_connect(event: ConnectEvent):
            self.tiempo_inicio = time.time()
            self.cola_comentarios = asyncio.Queue(maxsize=5)
            self.actualizar_estado("● En Vivo", "#25F4EE")
            self.log(f"[+] Conectado al Live de @{event.unique_id}")
            asyncio.create_task(self._trabajador_voz())

        @self.client.on(CommentEvent)
        async def on_comment(event: CommentEvent):
            if time.time() - self.tiempo_inicio < 2.0 or not self.cola_comentarios:
                return

            nick = event.user.nickname
            texto = event.comment
            clave = f"{event.user.unique_id}:{texto}"
            if clave in self.mensajes_recientes:
                return
            self.mensajes_recientes.append(clave)

            es_miembro = self._es_miembro_live(event.user)
            etiqueta = "[★] " if es_miembro else ""
            self.log(f"{etiqueta}{nick}: {texto}")

            if not self.var_tts_activo.get():
                return

            if self.var_solo_miembros.get() and not es_miembro:
                return

            if self.var_ignorar_emojis.get():
                texto = " ".join(emoji.replace_emoji(texto, replace="").split())

            if not texto:
                return

            if self.cola_comentarios.full():
                try:
                    self.cola_comentarios.get_nowait()
                    self.cola_comentarios.task_done()
                except asyncio.QueueEmpty:
                    pass

            await self.cola_comentarios.put(texto)

        @self.client.on(DisconnectEvent)
        async def on_disconnect(event: DisconnectEvent):
            self.log("[-] Desconectado del Live.")
            self.desconectar()

        try:
            self.log(f"Intentando conectar a @{usuario_limpio}...")
            self.client.run()
        except UserOfflineError:
            self.log(f"[!] @{usuario_limpio} no está en vivo en este momento.")
            self.desconectar()
        except Exception as e:
            self.log(f"[!] Error: {e}")
            self.desconectar()

    async def _trabajador_voz(self):
        while self.conectado:
            try:
                texto = await asyncio.wait_for(self.cola_comentarios.get(), timeout=0.5)
            except asyncio.TimeoutError:
                continue

            try:
                voz_id = self.voces[self.var_voz.get()]
                velocidad = f"+{self.var_velocidad.get()}%"
                comunicador = edge_tts.Communicate(texto, voz_id, rate=velocidad)
                buffer_audio = io.BytesIO()

                async for chunk in comunicador.stream():
                    if chunk["type"] == "audio":
                        buffer_audio.write(chunk["data"])

                buffer_audio.seek(0)
                pygame.mixer.music.load(buffer_audio, "mp3")
                pygame.mixer.music.play()

                while pygame.mixer.music.get_busy() and self.conectado:
                    await asyncio.sleep(0.05)
            except Exception as e:
                self.log(f"[!] Error de voz: {e}")
            finally:
                self.cola_comentarios.task_done()


if __name__ == "__main__":
    root = tk.Tk()
    app = TikTokBotGUI(root)
    root.mainloop()