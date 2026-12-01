import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog
from config import USUARIO_DEFAULT, VOCES_DISPONIBLES
from core.event_bus import EventBus
from core.tiktok_service import TikTokService
from core.command_handler import CommandHandler
from services.tts_service import TTSService
from services.spotify_service import SpotifyService
from services.sticker_manager import StickerManager


class MainWindow:
    def __init__(
        self,
        root: tk.Tk,
        bus: EventBus,
        tiktok: TikTokService,
        tts: TTSService,
        spotify: SpotifyService,
        comandos: CommandHandler,
        stickers: StickerManager,
    ):
        self.root = root
        self.bus = bus
        self.tiktok = tiktok
        self.tts = tts
        self.spotify = spotify
        self.comandos = comandos
        self.stickers = stickers
        self.ultimo_sticker_id: str | None = None

        self.root.title("TikTok Live Bot - TTS, Spotify y Stickers")
        self.root.geometry("680x570")
        self.root.configure(bg="#121212")

        self.var_tts_activo = tk.BooleanVar(value=True)
        self.var_ignorar_emojis = tk.BooleanVar(value=True)
        self.var_solo_miembros = tk.BooleanVar(value=False)
        self.var_musica_solo_miembros = tk.BooleanVar(value=False)

        self._construir_ui()
        self._registrar_eventos()

    def _construir_ui(self):
        estilo = ttk.Style()
        estilo.theme_use("clam")
        estilo.configure("TFrame", background="#121212")
        estilo.configure("TLabel", background="#121212", foreground="#EAEAEA", font=("Segoe UI", 10))
        estilo.configure("TCheckbutton", background="#121212", foreground="#EAEAEA", font=("Segoe UI", 10))

        # --- Fila 1: Conexión ---
        frame_top = ttk.Frame(self.root, padding=(12, 12, 12, 6))
        frame_top.pack(fill="x")

        ttk.Label(frame_top, text="Usuario Live:").pack(side="left", padx=(0, 6))
        self.var_usuario = tk.StringVar(value=USUARIO_DEFAULT)
        self.entry_usuario = ttk.Entry(frame_top, textvariable=self.var_usuario, width=22, font=("Segoe UI", 10))
        self.entry_usuario.pack(side="left", padx=(0, 10))

        self.btn_conectar = tk.Button(
            frame_top, text="Conectar", bg="#FE2C55", fg="white", relief="flat",
            font=("Segoe UI", 10, "bold"), padx=14, pady=3, command=self._toggle_conexion
        )
        self.btn_conectar.pack(side="left")

        self.lbl_estado = tk.Label(
            frame_top, text="● Desconectado", bg="#121212", fg="#888888", font=("Segoe UI", 9, "bold")
        )
        self.lbl_estado.pack(side="right")

        # --- Fila 2: Configuración TTS ---
        frame_cfg = ttk.Frame(self.root, padding=(12, 4))
        frame_cfg.pack(fill="x")

        ttk.Label(frame_cfg, text="Voz:").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=4)
        self.var_voz = tk.StringVar(value=list(VOCES_DISPONIBLES.keys())[0])
        combo_voz = ttk.Combobox(
            frame_cfg, textvariable=self.var_voz, values=list(VOCES_DISPONIBLES.keys()), state="readonly", width=25
        )
        combo_voz.grid(row=0, column=1, sticky="w", pady=4)
        combo_voz.bind("<<ComboboxSelected>>", lambda _: self._actualizar_tts())

        ttk.Label(frame_cfg, text="Velocidad:").grid(row=0, column=2, sticky="w", padx=(16, 6), pady=4)
        self.var_velocidad = tk.IntVar(value=15)
        tk.Scale(
            frame_cfg, from_=0, to=35, orient="horizontal", variable=self.var_velocidad,
            bg="#121212", fg="#EAEAEA", highlightthickness=0, troughcolor="#2A2A2A", length=120,
            command=lambda _: self._actualizar_tts()
        ).grid(row=0, column=3, sticky="w")

        # --- Fila 3: Filtros de voz ---
        frame_opts = ttk.Frame(self.root, padding=(12, 4))
        frame_opts.pack(fill="x")

        ttk.Checkbutton(
            frame_opts, text="Leer voz", variable=self.var_tts_activo, command=self._actualizar_tts
        ).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(frame_opts, text="Ignorar emojis", variable=self.var_ignorar_emojis).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(frame_opts, text="Solo miembros (Quiéreme)", variable=self.var_solo_miembros).pack(side="left")

        tk.Button(
            frame_opts, text="Vaciar cola", bg="#2A2A2A", fg="#EAEAEA", relief="flat",
            font=("Segoe UI", 9), padx=10, command=self._vaciar_cola
        ).pack(side="right")

        # --- Fila 4: Controles de Spotify y Stickers ---
        frame_extra = ttk.Frame(self.root, padding=(12, 6))
        frame_extra.pack(fill="x")

        ttk.Checkbutton(
            frame_extra,
            text="!musica solo miembros",
            variable=self.var_musica_solo_miembros,
            command=self._actualizar_permiso_musica,
        ).pack(side="left", padx=(0, 12))

        tk.Button(
            frame_extra, text="⏭ Saltar canción", bg="#1DB954", fg="white", relief="flat",
            font=("Segoe UI", 9, "bold"), padx=10, pady=2, command=self._saltar_cancion
        ).pack(side="left", padx=(0, 10))

        self.btn_asignar_sticker = tk.Button(
            frame_extra, text="🔊 Asignar sonido a sticker", bg="#2A2A2A", fg="#EAEAEA", relief="flat",
            font=("Segoe UI", 9), padx=10, pady=2, command=self._asignar_sonido_sticker
        )
        self.btn_asignar_sticker.pack(side="right")

        # --- Log ---
        frame_log = ttk.Frame(self.root, padding=12)
        frame_log.pack(fill="both", expand=True)

        self.txt_log = scrolledtext.ScrolledText(
            frame_log, bg="#1E1E1E", fg="#F1F1F1", insertbackground="white",
            font=("Consolas", 10), relief="flat", state="disabled", wrap="word"
        )
        self.txt_log.pack(fill="both", expand=True)

    def _registrar_eventos(self):
        self.bus.suscribir("SISTEMA_LOG", lambda d: self.log(d["mensaje"]))
        self.bus.suscribir("SISTEMA_ESTADO", self._on_estado)
        self.bus.suscribir("CHAT_COMENTARIO", self._on_comentario)
        self.bus.suscribir("CHAT_STICKER", self._on_sticker)
        self.bus.suscribir("LIVE_REGALO", lambda d: self.log(
            f"[🎁] {d['nickname']} envió {d['cantidad']}x {d['regalo']} ({d['diamantes']} diam.)"
        ))
        self.bus.suscribir("LIVE_SEGUIDOR", lambda d: self.log(f"[+] Nuevo seguidor: {d['nickname']}"))

    def _actualizar_tts(self):
        self.tts.configurar(
            nombre_voz=self.var_voz.get(),
            velocidad=self.var_velocidad.get(),
            activo=self.var_tts_activo.get(),
        )

    def _actualizar_permiso_musica(self):
        self.comandos.solo_miembros_musica = self.var_musica_solo_miembros.get()

    def _saltar_cancion(self):
        _, msg = self.spotify.saltar_cancion()
        self.log(f"[Spotify] {msg}")

    def _asignar_sonido_sticker(self):
        if not self.ultimo_sticker_id:
            self.log("[!] Primero pide que manden un sticker en el chat para detectar su ID.")
            return
        ruta = filedialog.askopenfilename(
            title=f"Selecciona audio para el sticker {self.ultimo_sticker_id}",
            initialdir="assets/sounds",
            filetypes=[("Archivos de audio", "*.mp3 *.wav *.ogg")],
        )
        if ruta:
            self.stickers.asignar_sonido(self.ultimo_sticker_id, ruta)
            self.log(f"[✅ Sticker] ID {self.ultimo_sticker_id} vinculado a: {ruta}")

    def _vaciar_cola(self):
        self.tts.vaciar_cola()
        self.log("[*] Cola de voz vaciada.")

    def _toggle_conexion(self):
        if not self.tiktok.conectado:
            usuario = self.var_usuario.get().strip()
            if not usuario:
                return
            self.btn_conectar.configure(text="Desconectar", bg="#444444")
            self.entry_usuario.configure(state="disabled")
            self.lbl_estado.configure(text="● Conectando...", fg="#FFA500")
            self.tiktok.conectar(usuario)
        else:
            self.tiktok.desconectar()

    def _on_estado(self, datos: dict):
        def _ui():
            if datos["conectado"]:
                self.lbl_estado.configure(text="● En Vivo", fg="#25F4EE")
            else:
                self.btn_conectar.configure(text="Conectar", bg="#FE2C55")
                self.entry_usuario.configure(state="normal")
                self.lbl_estado.configure(text="● Desconectado", fg="#888888")
        self.root.after(0, _ui)

    def _on_comentario(self, datos: dict):
        etiqueta = "[★] " if datos["es_miembro"] else ""
        self.log(f"{etiqueta}{datos['nickname']}: {datos['texto']}")

    def _on_sticker(self, datos: dict):
        self.ultimo_sticker_id = datos["emote_id"]
        self.root.after(0, lambda: self.btn_asignar_sticker.configure(
            text=f"🔊 Asignar a ID: {self.ultimo_sticker_id[-6:]}"
        ))

    def log(self, mensaje: str):
        def _append():
            self.txt_log.configure(state="normal")
            self.txt_log.insert("end", mensaje + "\n")
            self.txt_log.see("end")
            self.txt_log.configure(state="disabled")
        self.root.after(0, _append)