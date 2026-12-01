import spotipy
from spotipy.oauth2 import SpotifyOAuth


class SpotifyService:
    def __init__(self, client_id: str, client_secret: str, redirect_uri: str = "http://127.0.0.1:8888/callback"):
        self.sp = None
        self.habilitado = False

        if client_id and client_secret and "TU_CLIENT" not in client_id:
            try:
                alcances = "user-modify-playback-state user-read-playback-state"
                auth_manager = SpotifyOAuth(
                    client_id=client_id,
                    client_secret=client_secret,
                    redirect_uri=redirect_uri,
                    scope=alcances,
                    cache_path=".cache-spotify",
                    open_browser=True,
                )
                self.sp = spotipy.Spotify(auth_manager=auth_manager)
                self.habilitado = True
            except Exception as e:
                print(f"[!] Error inicializando Spotify: {e}")

    def agregar_a_cola(self, consulta: str) -> tuple[bool, str]:
        """Busca una canción en Spotify y la añade a la cola de reproducción activa."""
        if not self.habilitado or not self.sp:
            return False, "Spotify no está configurado."

        try:
            resultados = self.sp.search(q=consulta, limit=1, type="track")
            items = resultados.get("tracks", {}).get("items", [])
            if not items:
                return False, f"No encontré '{consulta}' en Spotify."

            cancion = items[0]
            uri = cancion["uri"]
            nombre = cancion["name"]
            artista = cancion["artists"][0]["name"]

            self.sp.add_to_queue(uri=uri)
            return True, f"Agregada a la cola: {nombre} - {artista}"

        except spotipy.exceptions.SpotifyException as e:
            if e.http_status == 404:
                return False, "Abre Spotify y pon una canción en pausa/play primero (sin dispositivo activo)."
            if e.http_status == 403:
                return False, "La cuenta conectada necesita Spotify Premium para controlar la cola."
            return False, f"Error de Spotify: {e.msg}"
        except Exception as e:
            return False, f"Error inesperado en Spotify: {e}"

    def saltar_cancion(self) -> tuple[bool, str]:
        if not self.habilitado or not self.sp:
            return False, "Spotify no está configurado."
        try:
            self.sp.next_track()
            return True, "Canción saltada."
        except Exception as e:
            return False, f"No se pudo saltar: {e}"