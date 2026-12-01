from collections import deque
from datetime import datetime
import threading
import tkinter as tk
from tkinter import filedialog
import customtkinter as ctk
from config import USUARIO_DEFAULT, VOCES_DISPONIBLES
from core.event_bus import EventBus
from core.tiktok_service import TikTokService
from core.command_handler import CommandHandler
from services.tts_service import TTSService
from services.spotify_service import SpotifyService
from services.sticker_manager import StickerManager

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")
ctk.set_widget_scaling(1.22)


class MainWindow:
    def __init__(
        self,
        root: ctk.CTk,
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

        self.cnt_mensajes = 0
        self.cnt_regalos = 0
        self.cnt_seguidores = 0
        self.cnt_niveles = 0

        # Historial estructurado: (categoria, hora, segmentos)
        self._historial_eventos: deque[tuple[str, str, list[tuple[str, str]]]] = deque(maxlen=500)

        self.BG_WINDOW = "#0B0B0E"
        self.BG_CARD = "#15151B"
        self.BG_ELEVATED = "#1E1E26"
        self.ACCENT_PINK = "#FE2C55"
        self.ACCENT_PINK_HOVER = "#D91E43"
        self.ACCENT_CYAN = "#25F4EE"
        self.ACCENT_SPOTIFY = "#1DB954"
        self.ACCENT_SPOTIFY_HOVER = "#179844"
        self.ACCENT_GOLD = "#F5B041"
        self.TEXT_PRIMARY = "#F4F4F6"
        self.TEXT_MUTED = "#9A9AA8"

        self.root.title("TikTok Live Studio — Panel de Control")
        self.root.geometry("1160x840")
        self.root.minsize(1000, 750)
        self.root.configure(fg_color=self.BG_WINDOW)

        self.var_usuario = tk.StringVar(value=USUARIO_DEFAULT)
        self.var_tts_activo = tk.BooleanVar(value=True)
        self.var_ignorar_emojis = tk.BooleanVar(value=True)
        self.var_voz = tk.StringVar(value=list(VOCES_DISPONIBLES.keys())[0])
        self.var_velocidad = tk.IntVar(value=15)
        self.var_filtro_voz = tk.StringVar(value="Todos")
        self.var_filtro_musica = tk.StringVar(value="Todos")
        self.var_vista_feed = tk.StringVar(value="Todos")

        self._construir_ui()
        self._registrar_eventos()
        self._refrescar_estado_spotify()

    def _construir_ui(self):
        # ==================== 1. BARRA SUPERIOR DE CONEXIÓN ====================
        top_card = ctk.CTkFrame(
            self.root,
            fg_color=self.BG_CARD,
            corner_radius=16,
            border_width=1,
            border_color="#2A2A36",
        )
        top_card.pack(fill="x", padx=20, pady=(18, 12))

        izq = ctk.CTkFrame(top_card, fg_color="transparent")
        izq.pack(side="left", padx=18, pady=16)

        ctk.CTkLabel(
            izq,
            text="⚡ LIVE STUDIO",
            font=ctk.CTkFont(family="Segoe UI", size=19, weight="bold"),
            text_color=self.ACCENT_CYAN,
        ).pack(side="left", padx=(0, 18))

        self.entry_usuario = ctk.CTkEntry(
            izq,
            textvariable=self.var_usuario,
            placeholder_text="@usuario_tiktok",
            width=260,
            height=44,
            corner_radius=12,
            fg_color=self.BG_ELEVATED,
            border_color="#383846",
            font=ctk.CTkFont(family="Segoe UI", size=15),
        )
        self.entry_usuario.pack(side="left", padx=(0, 14))

        self.btn_conectar = ctk.CTkButton(
            izq,
            text="▶ Conectar al Live",
            command=self._toggle_conexion,
            width=190,
            height=44,
            corner_radius=12,
            fg_color=self.ACCENT_PINK,
            hover_color=self.ACCENT_PINK_HOVER,
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
        )
        self.btn_conectar.pack(side="left")

        der = ctk.CTkFrame(top_card, fg_color="transparent")
        der.pack(side="right", padx=18, pady=16)

        self.badge_estado = ctk.CTkLabel(
            der,
            text="   ● OFFLINE   ",
            fg_color=self.BG_ELEVATED,
            text_color=self.TEXT_MUTED,
            corner_radius=22,
            height=38,
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
        )
        self.badge_estado.pack(side="right")

        # ==================== 2. PESTAÑAS DE CONTROL ====================
        self.tabs = ctk.CTkTabview(
            self.root,
            height=225,
            corner_radius=16,
            fg_color=self.BG_CARD,
            border_width=1,
            border_color="#2A2A36",
            segmented_button_fg_color=self.BG_ELEVATED,
            segmented_button_selected_color=self.ACCENT_PINK,
            segmented_button_selected_hover_color=self.ACCENT_PINK_HOVER,
            segmented_button_unselected_color=self.BG_ELEVATED,
            segmented_button_unselected_hover_color="#2E2E3B",
            text_color=self.TEXT_PRIMARY,
        )
        self.tabs.pack(fill="x", padx=20, pady=(0, 12))
        self.tabs._segmented_button.configure(
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            height=38,
        )

        tab_tts = self.tabs.add("🎙️  Voz & Lectura")
        tab_spotify = self.tabs.add("🎵  Música Spotify")
        tab_stickers = self.tabs.add("✨  Stickers & Alertas")

        # ---------- PESTAÑA 1: VOZ & LECTURA ----------
        tts_row1 = ctk.CTkFrame(tab_tts, fg_color="transparent")
        tts_row1.pack(fill="x", padx=14, pady=(12, 14))

        self.switch_tts = ctk.CTkSwitch(
            tts_row1,
            text="Voz Activa",
            variable=self.var_tts_activo,
            command=self._actualizar_tts,
            switch_width=48,
            switch_height=24,
            progress_color=self.ACCENT_CYAN,
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
        )
        self.switch_tts.pack(side="left", padx=(0, 22))

        ctk.CTkLabel(
            tts_row1, text="Voz:", text_color=self.TEXT_MUTED, font=ctk.CTkFont(size=14, weight="bold")
        ).pack(side="left", padx=(0, 8))

        self.combo_voz = ctk.CTkComboBox(
            tts_row1,
            variable=self.var_voz,
            values=list(VOCES_DISPONIBLES.keys()),
            command=lambda _: self._actualizar_tts(),
            width=285,
            height=38,
            corner_radius=10,
            fg_color=self.BG_ELEVATED,
            border_color="#383846",
            button_color="#383846",
            font=ctk.CTkFont(size=14),
            dropdown_font=ctk.CTkFont(size=14),
            state="readonly",
        )
        self.combo_voz.pack(side="left", padx=(0, 22))

        ctk.CTkLabel(
            tts_row1, text="Velocidad:", text_color=self.TEXT_MUTED, font=ctk.CTkFont(size=14, weight="bold")
        ).pack(side="left", padx=(0, 8))

        self.slider_vel = ctk.CTkSlider(
            tts_row1,
            from_=0,
            to=35,
            number_of_steps=35,
            variable=self.var_velocidad,
            command=self._on_cambio_velocidad,
            width=165,
            height=20,
            progress_color=self.ACCENT_CYAN,
            button_color=self.ACCENT_CYAN,
        )
        self.slider_vel.pack(side="left", padx=(0, 10))

        self.lbl_vel = ctk.CTkLabel(
            tts_row1,
            text="+15%",
            text_color=self.ACCENT_CYAN,
            width=52,
            font=ctk.CTkFont(size=15, weight="bold"),
        )
        self.lbl_vel.pack(side="left")

        tts_row2 = ctk.CTkFrame(tab_tts, fg_color="transparent")
        tts_row2.pack(fill="x", padx=14, pady=(6, 8))

        ctk.CTkLabel(
            tts_row2, text="¿A quién leer?:", text_color=self.TEXT_MUTED, font=ctk.CTkFont(size=14, weight="bold")
        ).pack(side="left", padx=(0, 10))

        self.seg_filtro_voz = ctk.CTkSegmentedButton(
            tts_row2,
            values=["Todos", "Miembros y Super Fans", "Solo Super Fans"],
            variable=self.var_filtro_voz,
            selected_color="#2563EB",
            selected_hover_color="#1D4ED8",
            fg_color=self.BG_ELEVATED,
            font=ctk.CTkFont(size=13, weight="bold"),
            height=36,
        )
        self.seg_filtro_voz.pack(side="left", padx=(0, 18))

        ctk.CTkCheckBox(
            tts_row2,
            text="Ignorar emojis",
            variable=self.var_ignorar_emojis,
            checkbox_width=24,
            checkbox_height=24,
            fg_color=self.ACCENT_CYAN,
            font=ctk.CTkFont(size=14),
        ).pack(side="left")

        ctk.CTkButton(
            tts_row2,
            text="🔊 Probar voz",
            command=self._probar_voz,
            width=135,
            height=38,
            corner_radius=10,
            fg_color=self.BG_ELEVATED,
            hover_color="#2E2E3B",
            text_color=self.ACCENT_CYAN,
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(side="right")

        # ---------- PESTAÑA 2: MÚSICA SPOTIFY ----------
        sp_row1 = ctk.CTkFrame(tab_spotify, fg_color="transparent")
        sp_row1.pack(fill="x", padx=14, pady=(12, 12))

        ctk.CTkLabel(
            sp_row1,
            text="Permiso !musica:",
            text_color=self.TEXT_MUTED,
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(side="left", padx=(0, 10))

        self.seg_filtro_musica = ctk.CTkSegmentedButton(
            sp_row1,
            values=["Todos", "Miembros y Super Fans", "Solo Super Fans"],
            variable=self.var_filtro_musica,
            command=self._actualizar_permiso_musica,
            selected_color=self.ACCENT_SPOTIFY,
            selected_hover_color=self.ACCENT_SPOTIFY_HOVER,
            fg_color=self.BG_ELEVATED,
            font=ctk.CTkFont(size=13, weight="bold"),
            height=36,
        )
        self.seg_filtro_musica.pack(side="left")

        ctk.CTkButton(
            sp_row1,
            text="⏭ Saltar canción",
            command=self._saltar_cancion,
            width=175,
            height=38,
            corner_radius=10,
            fg_color=self.ACCENT_SPOTIFY,
            hover_color=self.ACCENT_SPOTIFY_HOVER,
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(side="right")

        sp_row2 = ctk.CTkFrame(tab_spotify, fg_color=self.BG_ELEVATED, corner_radius=10)
        sp_row2.pack(fill="x", padx=14, pady=(4, 6))

        self.lbl_spotify_cuenta = ctk.CTkLabel(
            sp_row2,
            text="Cuenta Spotify: Sin vincular",
            text_color=self.TEXT_MUTED,
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        self.lbl_spotify_cuenta.pack(side="left", padx=16, pady=10)

        ctk.CTkButton(
            sp_row2,
            text="🔗 Vincular / Cambiar cuenta",
            command=self._abrir_modal_spotify,
            height=34,
            corner_radius=8,
            fg_color="#2A2A36",
            hover_color="#383848",
            text_color=self.ACCENT_SPOTIFY,
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(side="right", padx=14, pady=8)

        # ---------- PESTAÑA 3: STICKERS & ALERTAS ----------
        st_row = ctk.CTkFrame(tab_stickers, fg_color="transparent")
        st_row.pack(fill="x", padx=14, pady=(16, 12))

        self.lbl_sticker_actual = ctk.CTkLabel(
            st_row,
            text="Último sticker detectado: Ninguno (manda uno en el chat)",
            text_color=self.TEXT_MUTED,
            font=ctk.CTkFont(size=15),
        )
        self.lbl_sticker_actual.pack(side="left")

        self.btn_asignar_sticker = ctk.CTkButton(
            st_row,
            text="🎵 Asignar sonido MP3",
            command=self._asignar_sonido_sticker,
            width=200,
            height=40,
            corner_radius=10,
            fg_color="#7C3AED",
            hover_color="#6D28D9",
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        self.btn_asignar_sticker.pack(side="right")

        st_tip = ctk.CTkFrame(tab_stickers, fg_color=self.BG_ELEVATED, corner_radius=10)
        st_tip.pack(fill="x", padx=14, pady=(4, 6))
        ctk.CTkLabel(
            st_tip,
            text="💡 Cuando alguien envíe un sticker exclusivo del canal, aparecerá arriba para vincularle un audio.",
            text_color=self.TEXT_MUTED,
            font=ctk.CTkFont(size=13),
        ).pack(padx=14, pady=10, anchor="w")

        # ==================== 3. CONSOLA EN VIVO CON FILTROS POR TIPO ====================
        log_card = ctk.CTkFrame(
            self.root,
            fg_color=self.BG_CARD,
            corner_radius=16,
            border_width=1,
            border_color="#2A2A36",
        )
        log_card.pack(fill="both", expand=True, padx=20, pady=(0, 18))

        log_header = ctk.CTkFrame(log_card, fg_color="transparent")
        log_header.pack(fill="x", padx=18, pady=(14, 10))

        # Botones de vista rápida por categoría de evento
        self.seg_vista_feed = ctk.CTkSegmentedButton(
            log_header,
            values=["Todos", "💬 Chat", "🎁 Regalos", "➕ Seguidores", "🆙 Niveles"],
            variable=self.var_vista_feed,
            command=lambda _: self._redibujar_consola(),
            selected_color=self.ACCENT_PINK,
            selected_hover_color=self.ACCENT_PINK_HOVER,
            fg_color=self.BG_ELEVATED,
            font=ctk.CTkFont(size=13, weight="bold"),
            height=34,
        )
        self.seg_vista_feed.pack(side="left")

        self.lbl_stats = ctk.CTkLabel(
            log_header,
            text="💬 0  |  🎁 0  |  ➕ 0  |  🆙 0",
            text_color=self.TEXT_MUTED,
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        self.lbl_stats.pack(side="left", padx=18)

        ctk.CTkButton(
            log_header,
            text="Limpiar",
            command=self._limpiar_consola,
            width=80,
            height=34,
            corner_radius=8,
            fg_color=self.BG_ELEVATED,
            hover_color="#2E2E3B",
            text_color=self.TEXT_MUTED,
            font=ctk.CTkFont(size=13),
        ).pack(side="right", padx=(8, 0))

        ctk.CTkButton(
            log_header,
            text="⏹ Silenciar cola",
            command=self._vaciar_cola,
            width=140,
            height=34,
            corner_radius=8,
            fg_color="#2E1A21",
            hover_color="#42222D",
            text_color="#FF7B8E",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(side="right")

        self.txt_log = ctk.CTkTextbox(
            log_card,
            fg_color="#101014",
            text_color=self.TEXT_PRIMARY,
            corner_radius=12,
            font=ctk.CTkFont(family="Consolas", size=14),
            activate_scrollbars=True,
        )
        self.txt_log.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.txt_log.configure(state="disabled")

        tb = self.txt_log._textbox
        tb.tag_config("hora", foreground="#5A5A6A", font=("Consolas", 13))
        tb.tag_config("sistema", foreground="#8E8E9E", font=("Consolas", 14))
        tb.tag_config("exito", foreground=self.ACCENT_CYAN, font=("Consolas", 14))
        tb.tag_config("alerta", foreground="#FF6B81", font=("Consolas", 14))
        tb.tag_config("superfan", foreground="#38BDF8", font=("Consolas", 14, "bold"))
        tb.tag_config("miembro", foreground=self.ACCENT_GOLD, font=("Consolas", 14, "bold"))
        tb.tag_config("normal", foreground="#D4D4DC", font=("Consolas", 14, "bold"))
        tb.tag_config("mensaje", foreground="#F4F4F6", font=("Consolas", 14))
        tb.tag_config("regalo", foreground="#FF4D79", font=("Consolas", 14, "bold"))
        tb.tag_config("seguidor", foreground="#34D399", font=("Consolas", 14, "bold"))
        tb.tag_config("nivel", foreground="#FBBF24", font=("Consolas", 14, "bold"))
        tb.tag_config("spotify", foreground=self.ACCENT_SPOTIFY, font=("Consolas", 14, "bold"))

    # ==================== VENTANA MODAL DE CONFIGURACIÓN SPOTIFY ====================
    def _abrir_modal_spotify(self):
        modal = ctk.CTkToplevel(self.root)
        modal.title("Vincular cuenta de Spotify")
        modal.geometry("500x340")
        modal.resizable(False, False)
        modal.configure(fg_color=self.BG_CARD)
        modal.transient(self.root)
        modal.grab_set()

        ctk.CTkLabel(
            modal,
            text="🎵 Configurar Spotify del Streamer",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=self.ACCENT_SPOTIFY,
        ).pack(pady=(18, 6))

        ctk.CTkLabel(
            modal,
            text="Al guardar, se abrirá el navegador para iniciar sesión\ncon la cuenta de Spotify Premium que reproducirá la música.",
            font=ctk.CTkFont(size=13),
            text_color=self.TEXT_MUTED,
        ).pack(pady=(0, 14))

        form = ctk.CTkFrame(modal, fg_color="transparent")
        form.pack(fill="x", padx=26)

        ctk.CTkLabel(form, text="Client ID:", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w")
        entry_id = ctk.CTkEntry(form, width=440, height=38, fg_color=self.BG_ELEVATED, font=ctk.CTkFont(size=13))
        entry_id.insert(0, self.spotify.client_id)
        entry_id.pack(pady=(4, 12))

        ctk.CTkLabel(form, text="Client Secret:", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w")
        entry_secret = ctk.CTkEntry(form, width=440, height=38, fg_color=self.BG_ELEVATED, show="*", font=ctk.CTkFont(size=13))
        entry_secret.insert(0, self.spotify.client_secret)
        entry_secret.pack(pady=(4, 16))

        botones = ctk.CTkFrame(modal, fg_color="transparent")
        botones.pack(fill="x", padx=26, pady=(4, 16))

        def _guardar_y_conectar():
            cid = entry_id.get().strip()
            csec = entry_secret.get().strip()
            if not cid or not csec:
                return
            self.spotify.guardar_config(cid, csec)
            modal.destroy()
            self._registrar_evento_log("sistema", [("[🎵 Spotify] Abriendo navegador para autorizar cuenta...\n", "spotify")])

            def _auth_thread():
                ok, msg = self.spotify.conectar(abrir_navegador=True, forzar_nueva_cuenta=True)
                self.root.after(0, self._refrescar_estado_spotify)
                tag = "spotify" if ok else "alerta"
                self._registrar_evento_log("sistema", [(f"[🎵 Spotify] {msg}\n", tag)])

            threading.Thread(target=_auth_thread, daemon=True).start()

        def _desvincular():
            self.spotify.desvincular()
            self._refrescar_estado_spotify()
            modal.destroy()
            self._registrar_evento_log("sistema", [("[🎵 Spotify] Sesión cerrada y desvinculada.\n", "sistema")])

        ctk.CTkButton(
            botones,
            text="Desvincular",
            command=_desvincular,
            width=125,
            height=38,
            fg_color="#2E1A21",
            hover_color="#42222D",
            text_color="#FF7B8E",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).pack(side="left")

        ctk.CTkButton(
            botones,
            text="Guardar y Conectar",
            command=_guardar_y_conectar,
            width=190,
            height=38,
            fg_color=self.ACCENT_SPOTIFY,
            hover_color=self.ACCENT_SPOTIFY_HOVER,
            font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(side="right")

    def _refrescar_estado_spotify(self):
        if self.spotify.habilitado and self.spotify.usuario_conectado:
            self.lbl_spotify_cuenta.configure(
                text=f"● Conectado como: {self.spotify.usuario_conectado}",
                text_color=self.ACCENT_SPOTIFY,
            )
        else:
            self.lbl_spotify_cuenta.configure(
                text="● Spotify sin vincular (haz clic en Vincular)",
                text_color=self.TEXT_MUTED,
            )

    def _registrar_eventos(self):
        self.bus.suscribir("SISTEMA_LOG", self._on_sistema_log)
        self.bus.suscribir("SISTEMA_ESTADO", self._on_estado)
        self.bus.suscribir("CHAT_COMENTARIO", self._on_comentario)
        self.bus.suscribir("CHAT_STICKER", self._on_sticker)
        self.bus.suscribir("LIVE_REGALO", self._on_regalo)
        self.bus.suscribir("LIVE_SEGUIDOR", self._on_seguidor)
        self.bus.suscribir("LIVE_NIVEL", self._on_nivel)

    def _actualizar_stats(self):
        self.lbl_stats.configure(
            text=f"💬 {self.cnt_mensajes}  |  🎁 {self.cnt_regalos}  |  ➕ {self.cnt_seguidores}  |  🆙 {self.cnt_niveles}"
        )

    def _on_sistema_log(self, datos: dict):
        msg = datos["mensaje"]
        if "Spotify" in msg:
            tag = "spotify"
        elif msg.startswith("[+]") or msg.startswith("[✅"):
            tag = "exito"
        elif msg.startswith("[!]"):
            tag = "alerta"
        else:
            tag = "sistema"
        self._registrar_evento_log("sistema", [(msg + "\n", tag)])

    def _on_cambio_velocidad(self, valor):
        self.lbl_vel.configure(text=f"+{int(valor)}%")
        self._actualizar_tts()

    def _actualizar_tts(self):
        self.tts.configurar(
            nombre_voz=self.var_voz.get(),
            velocidad=int(self.var_velocidad.get()),
            activo=self.var_tts_activo.get(),
        )

    def _probar_voz(self):
        self._actualizar_tts()
        self.tts.encolar_texto("Hola, así suena la voz seleccionada para el directo.")
        self._registrar_evento_log("sistema", [("[🔊 Prueba] Reproduciendo muestra de voz...\n", "exito")])

    def _actualizar_permiso_musica(self, seleccion: str):
        if seleccion == "Solo Super Fans":
            self.comandos.permiso_musica = "superfans"
        elif seleccion == "Miembros y Super Fans":
            self.comandos.permiso_musica = "miembros"
        else:
            self.comandos.permiso_musica = "todos"

    def _saltar_cancion(self):
        _, msg = self.spotify.saltar_cancion()
        self._registrar_evento_log("sistema", [(f"[🎵 Spotify] {msg}\n", "spotify")])

    def _asignar_sonido_sticker(self):
        if not self.ultimo_sticker_id:
            self._registrar_evento_log(
                "sistema", [("[!] Primero pide que manden un sticker en el chat para detectar su ID.\n", "alerta")]
            )
            return
        ruta = filedialog.askopenfilename(
            title=f"Selecciona audio para el sticker {self.ultimo_sticker_id}",
            initialdir="assets/sounds",
            filetypes=[("Archivos de audio", "*.mp3 *.wav *.ogg")],
        )
        if ruta:
            self.stickers.asignar_sonido(self.ultimo_sticker_id, ruta)
            self._registrar_evento_log(
                "sistema", [(f"[✅ Sticker] ID {self.ultimo_sticker_id} vinculado a: {ruta}\n", "exito")]
            )

    def _vaciar_cola(self):
        self.tts.vaciar_cola()
        self._registrar_evento_log("sistema", [("[*] Cola de voz silenciada y vaciada.\n", "sistema")])

    def _limpiar_consola(self):
        self._historial_eventos.clear()
        self.txt_log.configure(state="normal")
        self.txt_log.delete("1.0", "end")
        self.txt_log.configure(state="disabled")

    def _toggle_conexion(self):
        if not self.tiktok.conectado:
            usuario = self.var_usuario.get().strip()
            if not usuario:
                return
            self.btn_conectar.configure(text="⏹ Desconectar", fg_color="#3A3A46", hover_color="#4B4B59")
            self.entry_usuario.configure(state="disabled")
            self.badge_estado.configure(text="   ● CONECTANDO...   ", fg_color="#332815", text_color=self.ACCENT_GOLD)
            self.tiktok.conectar(usuario)
        else:
            self.tiktok.desconectar()

    def _on_estado(self, datos: dict):
        def _ui():
            if datos["conectado"]:
                self.badge_estado.configure(text="   ● EN VIVO   ", fg_color="#123130", text_color=self.ACCENT_CYAN)
            else:
                self.btn_conectar.configure(
                    text="▶ Conectar al Live",
                    fg_color=self.ACCENT_PINK,
                    hover_color=self.ACCENT_PINK_HOVER,
                )
                self.entry_usuario.configure(state="normal")
                self.badge_estado.configure(text="   ● OFFLINE   ", fg_color=self.BG_ELEVATED, text_color=self.TEXT_MUTED)
        self.root.after(0, _ui)

    def _on_comentario(self, datos: dict):
        self.cnt_mensajes += 1
        self.root.after(0, self._actualizar_stats)

        nivel_m = datos.get("nivel_miembro", 0)
        etiqueta_nv = f"[Nv.{nivel_m}] " if nivel_m > 0 else ""

        if datos.get("es_super_fan"):
            prefijo, tag_user = f"💎 {etiqueta_nv}{datos['nickname']}: ", "superfan"
        elif datos.get("es_miembro"):
            prefijo, tag_user = f"★ {etiqueta_nv}{datos['nickname']}: ", "miembro"
        else:
            prefijo, tag_user = f"{datos['nickname']}: ", "normal"

        self._registrar_evento_log("chat", [
            (prefijo, tag_user),
            (datos["texto"] + "\n", "mensaje"),
        ])

    def _on_regalo(self, datos: dict):
        self.cnt_regalos += datos.get("cantidad", 1)
        self.root.after(0, self._actualizar_stats)
        self._registrar_evento_log("regalos", [
            (f"🎁 {datos['nickname']} envió {datos['cantidad']}x {datos['regalo']} ({datos['diamantes']} diam.)\n", "regalo")
        ])

    def _on_seguidor(self, datos: dict):
        self.cnt_seguidores += 1
        self.root.after(0, self._actualizar_stats)
        self._registrar_evento_log("seguidores", [
            (f"➕ Nuevo seguidor: {datos['nickname']}\n", "seguidor")
        ])

    def _on_nivel(self, datos: dict):
        self.cnt_niveles += 1
        self.root.after(0, self._actualizar_stats)
        texto = (
            f"🆙 ¡{datos['nickname']} subió de nivel de {datos['tipo_nivel']}! "
            f"(Nv.{datos['nivel_anterior']} → Nv.{datos['nivel_nuevo']})\n"
        )
        self._registrar_evento_log("niveles", [(texto, "nivel")])

    def _on_sticker(self, datos: dict):
        self.ultimo_sticker_id = datos["emote_id"]
        def _ui():
            self.lbl_sticker_actual.configure(
                text=f"Último sticker detectado: ID {self.ultimo_sticker_id} (de {datos['nickname']})",
                text_color=self.ACCENT_CYAN,
            )
            self.btn_asignar_sticker.configure(text=f"🎵 Vincular ({self.ultimo_sticker_id[-6:]})")
        self.root.after(0, _ui)

    def _coincide_filtro(self, categoria: str) -> bool:
        vista = self.var_vista_feed.get()
        if vista == "Todos":
            return True
        mapa = {
            "💬 Chat": "chat",
            "🎁 Regalos": "regalos",
            "➕ Seguidores": "seguidores",
            "🆙 Niveles": "niveles",
        }
        return categoria == mapa.get(vista)

    def _registrar_evento_log(self, categoria: str, segmentos: list[tuple[str, str]]):
        hora = datetime.now().strftime("%H:%M ")
        self._historial_eventos.append((categoria, hora, segmentos))

        if not self._coincide_filtro(categoria):
            return

        def _append():
            self.txt_log.configure(state="normal")
            tb = self.txt_log._textbox
            tb.insert("end", hora, "hora")
            for texto, tag in segmentos:
                tb.insert("end", texto, tag)
            tb.see("end")
            self.txt_log.configure(state="disabled")
        self.root.after(0, _append)

    def _redibujar_consola(self):
        self.txt_log.configure(state="normal")
        tb = self.txt_log._textbox
        tb.delete("1.0", "end")
        for categoria, hora, segmentos in self._historial_eventos:
            if self._coincide_filtro(categoria):
                tb.insert("end", hora, "hora")
                for texto, tag in segmentos:
                    tb.insert("end", texto, tag)
        tb.see("end")
        self.txt_log.configure(state="disabled")

    def log(self, mensaje: str):
        self._registrar_evento_log("sistema", [(mensaje + "\n", "sistema")])