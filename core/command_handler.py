import time
from core.event_bus import EventBus
from services.spotify_service import SpotifyService


class CommandHandler:
    def __init__(self, bus: EventBus, spotify: SpotifyService):
        self.bus = bus
        self.spotify = spotify
        self.cooldown_segundos = 10
        self._ultimos_pedidos: dict[str, float] = {}
        self.permiso_musica = "todos"  # "todos", "miembros", "superfans"

    def procesar_mensaje(self, datos: dict) -> bool:
        """
        Evalúa si el comentario es un comando.
        Retorna True si fue un comando (para que el TTS no lo lea como chat normal).
        """
        texto: str = datos["texto"].strip()
        if not texto.startswith("!"):
            return False

        partes = texto.split(" ", 1)
        comando = partes[0].lower()
        argumento = partes[1].strip() if len(partes) > 1 else ""

        if comando in ("!musica", "!música", "!song", "!pedir", "!sr"):
            if self.permiso_musica == "superfans" and not datos.get("es_super_fan", False):
                self.bus.publicar("SISTEMA_LOG", {
                    "mensaje": f"[Spotify] {datos['nickname']} intentó pedir música (solo Super Fans)."
                })
                return True

            if self.permiso_musica == "miembros" and not datos.get("es_miembro", False):
                self.bus.publicar("SISTEMA_LOG", {
                    "mensaje": f"[Spotify] {datos['nickname']} intentó pedir música (solo Miembros/Super Fans)."
                })
                return True

            if not argumento:
                self.bus.publicar("SISTEMA_LOG", {
                    "mensaje": f"[Spotify] {datos['nickname']} usó {comando} sin escribir el nombre de la canción."
                })
                return True

            ahora = time.time()
            uid = datos["usuario_id"]
            if ahora - self._ultimos_pedidos.get(uid, 0) < self.cooldown_segundos:
                return True
            self._ultimos_pedidos[uid] = ahora

            ok, respuesta = self.spotify.agregar_a_cola(argumento)
            icono = "🎵" if ok else "⚠️"
            self.bus.publicar("SISTEMA_LOG", {"mensaje": f"[{icono} Spotify] ({datos['nickname']}) {respuesta}"})
            return True

        return False