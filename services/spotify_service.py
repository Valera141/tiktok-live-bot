import json
import os
import spotipy
from spotipy.oauth2 import SpotifyOAuth


class SpotifyService:
    def __init__(
        self,
        default_client_id: str = "",
        default_client_secret: str = "",
        redirect_uri: str = "http://127.0.0.1:8888/callback",
        archivo_config: str = "spotify_config.json",
    ):
        self.archivo_config = archivo_config
        self.redirect_uri = redirect_uri
        self.cache_path = ".cache-spotify"

        self.client_id = default_client_id
        self.client_secret = default_client_secret
        self.sp: spotipy.Spotify | None = None
        self.habilitado = False
        self.usuario_conectado = ""

        self._cargar_config()
        if self.client_id and self.client_secret and os.path.exists(self.cache_path):
            self.conectar(abrir_navegador=False)

    def _cargar_config(self):
        if os.path.exists(self.archivo_config):
            try:
                with open(self.archivo_config, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.client_id = data.get("client_id", self.client_id)
                    self.client_secret = data.get("client_secret", self.client_secret)
                    self.redirect_uri = data.get("redirect_uri", self.redirect_uri)
            except Exception:
                pass

    def guardar_config(self, client_id: str, client_secret: str):
        self.client_id = client_id.strip()
        self.client_secret = client_secret.strip()
        with open(self.archivo_config, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "redirect_uri": self.redirect_uri,
                },
                f,
                indent=4,
            )

    def conectar(self, abrir_navegador: bool = True, forzar_nueva_cuenta: bool = False) -> tuple[bool, str]:
        if not self.client_id or not self.client_secret or "TU_CLIENT" in self.client_id:
            self.habilitado = False
            return False, "Falta configurar Client ID y Client Secret."

        if forzar_nueva_cuenta and os.path.exists(self.cache_path):
            try:
                os.remove(self.cache_path)
            except Exception:
                pass

        try:
            alcances = "user-modify-playback-state user-read-playback-state user-read-private"
            auth_manager = SpotifyOAuth(
                client_id=self.client_id,
                client_secret=self.client_secret,
                redirect_uri=self.redirect_uri,
                scope=alcances,
                cache_path=self.cache_path,
                open_browser=abrir_navegador,
                show_dialog=forzar_nueva_cuenta,
            )
            self.sp = spotipy.Spotify(auth_manager=auth_manager)
            perfil = self.sp.current_user()
            self.usuario_conectado = perfil.get("display_name") or perfil.get("id") or "Usuario"
            self.habilitado = True
            return True, f"Spotify conectado como: {self.usuario_conectado}"
        except Exception as e:
            self.habilitado = False
            self.usuario_conectado = ""
            return False, f"No se pudo vincular Spotify: {e}"

    def desvincular(self):
        self.sp = None
        self.habilitado = False
        self.usuario_conectado = ""
        if os.path.exists(self.cache_path):
            try:
                os.remove(self.cache_path)
            except Exception:
                pass

    def agregar_a_cola(self, consulta: str) -> tuple[bool, str]:
        if not self.habilitado or not self.sp:
            return False, "Spotify no está vinculado. Ve a la pestaña Música Spotify para conectar una cuenta."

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
            return False, "Spotify no está vinculado."
        try:
            self.sp.next_track()
            return True, "Canción saltada."
        except Exception as e:
            return False, f"No se pudo saltar: {e}"