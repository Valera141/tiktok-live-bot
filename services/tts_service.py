import asyncio
import io
import os
import threading
import edge_tts
import pygame
from config import VOCES_DISPONIBLES, MAX_COLA_TTS


class TTSService:
    def __init__(self, on_error=None):
        pygame.mixer.init()
        self.on_error = on_error
        self.voz_actual = "es-MX-JorgeNeural"
        self.velocidad = 15
        self.activo = True

        self._loop = asyncio.new_event_loop()
        self._cola: asyncio.Queue[str] | None = None
        threading.Thread(target=self._iniciar_bucle, daemon=True).start()

    def _iniciar_bucle(self):
        asyncio.set_event_loop(self._loop)
        self._cola = asyncio.Queue(maxsize=MAX_COLA_TTS)
        self._loop.run_until_complete(self._trabajador())

    def configurar(self, nombre_voz: str | None = None, velocidad: int | None = None, activo: bool | None = None):
        if nombre_voz and nombre_voz in VOCES_DISPONIBLES:
            self.voz_actual = VOCES_DISPONIBLES[nombre_voz]
        if velocidad is not None:
            self.velocidad = velocidad
        if activo is not None:
            self.activo = activo

    def encolar_texto(self, texto: str):
        if not self.activo or not texto or not self._cola:
            return

        def _put():
            if self._cola.full():
                try:
                    self._cola.get_nowait()
                    self._cola.task_done()
                except asyncio.QueueEmpty:
                    pass
            self._cola.put_nowait(texto)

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
            texto = await self._cola.get()
            try:
                if not self.activo:
                    continue
                comunicador = edge_tts.Communicate(texto, self.voz_actual, rate=f"+{self.velocidad}%")
                buffer = io.BytesIO()
                async for chunk in comunicador.stream():
                    if chunk["type"] == "audio":
                        buffer.write(chunk["data"])

                buffer.seek(0)
                pygame.mixer.music.load(buffer, "mp3")
                pygame.mixer.music.play()

                while pygame.mixer.music.get_busy() and self.activo:
                    await asyncio.sleep(0.05)
            except Exception as e:
                if self.on_error:
                    self.on_error(f"[!] Error de voz: {e}")
            finally:
                self._cola.task_done()