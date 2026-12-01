import asyncio
import io
import os
import re
import threading
import edge_tts
import pygame
from config import VOCES_DISPONIBLES, MAX_COLA_TTS
from core.tts_normalizer import TTSNormalizer


class TTSService:
    def __init__(self, on_error=None):
        pygame.mixer.init()
        self.on_error = on_error
        self.normalizer = TTSNormalizer()
        self.voz_actual = "es-MX-DaliaNeural"
        self.pitch_actual = "+0Hz"
        self.velocidad = 15
        self.volumen = 1.0
        self.activo = True

        if VOCES_DISPONIBLES:
            primera = next(iter(VOCES_DISPONIBLES.values()))
            if isinstance(primera, tuple):
                self.voz_actual, self.pitch_actual = primera
            else:
                self.voz_actual = primera

        self._loop = asyncio.new_event_loop()
        # Cada elemento en cola es: (texto, voz_override, pitch_override)
        self._cola: asyncio.Queue[tuple[str, str | None, str | None]] | None = None
        threading.Thread(target=self._iniciar_bucle, daemon=True).start()

    def _iniciar_bucle(self):
        asyncio.set_event_loop(self._loop)
        self._cola = asyncio.Queue(maxsize=MAX_COLA_TTS)
        self._loop.run_until_complete(self._trabajador())

    def configurar(
        self,
        nombre_voz: str | None = None,
        velocidad: int | None = None,
        pitch: int | None = None,
        volumen: int | None = None,
        activo: bool | None = None,
    ):
        if nombre_voz and nombre_voz in VOCES_DISPONIBLES:
            valor = VOCES_DISPONIBLES[nombre_voz]
            if isinstance(valor, tuple):
                self.voz_actual, self.pitch_actual = valor
            else:
                self.voz_actual = valor
                self.pitch_actual = "+0Hz"

        if pitch is not None:
            pitch_lim = max(-50, min(50, int(pitch)))
            signo = "+" if pitch_lim >= 0 else ""
            self.pitch_actual = f"{signo}{pitch_lim}Hz"

        if velocidad is not None:
            self.velocidad = max(-50, min(100, int(velocidad)))

        if volumen is not None:
            self.volumen = max(0.0, min(1.0, float(volumen) / 100.0))
            pygame.mixer.music.set_volume(self.volumen)

        if activo is not None:
            self.activo = bool(activo)
            if not self.activo and pygame.mixer.music.get_busy():
                pygame.mixer.music.stop()

    def _preparar_texto_hablado(self, texto: str) -> str:
        """Separa 'Usuario dice: mensaje' si viene formateado así y normaliza ambos."""
        m = re.match(r"^(.+?)\s+dice:\s*(.+)$", texto.strip(), flags=re.IGNORECASE | re.DOTALL)
        if m:
            autor_raw, mensaje_raw = m.groups()
            return self.normalizer.formatear_lectura_chat(
                nickname=autor_raw,
                mensaje=mensaje_raw,
                ignorar_emojis=False,  # El filtro de emojis ya lo aplicó CommandHandler si estaba activo
            )
        return self.normalizer.normalizar_mensaje(texto, ignorar_emojis=False)

    def encolar_texto(self, texto: str, nombre_voz_temporal: str | None = None):
        """Encola texto normalizado para leerse. Si se indica `nombre_voz_temporal`, usa esa voz solo para este mensaje."""
        if not self.activo or not texto or not self._cola:
            return

        texto_limpio = self._preparar_texto_hablado(texto)
        if not texto_limpio:
            return

        voz_override = None
        pitch_override = None
        if nombre_voz_temporal and nombre_voz_temporal in VOCES_DISPONIBLES:
            val = VOCES_DISPONIBLES[nombre_voz_temporal]
            if isinstance(val, tuple):
                voz_override, pitch_override = val
            else:
                voz_override, pitch_override = val, "+0Hz"

        def _put():
            if self._cola.full():
                try:
                    self._cola.get_nowait()
                    self._cola.task_done()
                except asyncio.QueueEmpty:
                    pass
            self._cola.put_nowait((texto_limpio, voz_override, pitch_override))

        self._loop.call_soon_threadsafe(_put)

    def vaciar_cola(self):
        if not self._cola:
            return

        def _clear():
            while not self._cola.empty():
                try:
                    self._cola.get_nowait()
                    self._cola.task_done()
                except asyncio.QueueEmpty:
                    break
            if pygame.mixer.music.get_busy():
                pygame.mixer.music.stop()

        self._loop.call_soon_threadsafe(_clear)

    def reproducir_sonido(self, ruta_archivo: str, volumen: float = 0.85):
        """Reproduce un efecto MP3/WAV en paralelo sin cortar la voz del TTS."""
        if not os.path.exists(ruta_archivo):
            if self.on_error:
                self.on_error(f"[!] Audio no encontrado: {ruta_archivo}")
            return
        try:
            efecto = pygame.mixer.Sound(ruta_archivo)
            efecto.set_volume(volumen)
            efecto.play()
        except Exception as e:
            if self.on_error:
                self.on_error(f"[!] Error reproduciendo efecto: {e}")

    async def _trabajador(self):
        while True:
            texto, voz_override, pitch_override = await self._cola.get()
            try:
                if not self.activo:
                    continue

                voz_usar = voz_override or self.voz_actual
                pitch_usar = pitch_override or self.pitch_actual
                signo_vel = "+" if self.velocidad >= 0 else ""
                rate_str = f"{signo_vel}{self.velocidad}%"

                comunicador = edge_tts.Communicate(
                    texto,
                    voz_usar,
                    rate=rate_str,
                    pitch=pitch_usar,
                )
                buffer = io.BytesIO()
                async for chunk in comunicador.stream():
                    if chunk["type"] == "audio":
                        buffer.write(chunk["data"])

                buffer.seek(0)
                pygame.mixer.music.load(buffer, "mp3")
                pygame.mixer.music.set_volume(self.volumen)
                pygame.mixer.music.play()

                while pygame.mixer.music.get_busy() and self.activo:
                    await asyncio.sleep(0.05)
            except Exception as e:
                if self.on_error:
                    self.on_error(f"[!] Error de voz: {e}")
            finally:
                self._cola.task_done()