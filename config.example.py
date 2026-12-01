import os

os.environ["WHITELIST_AUTHENTICATED_SESSION_ID_HOST"] = "api.eulerstream.com"

USUARIO_DEFAULT = "@usuario"
IDC_DEFAULT = "alisg"
MAX_COLA_TTS = 5
SEGUNDOS_GRACIA_INICIO = 2.0

VOCES_DISPONIBLES = {
    "Jorge (México - Hombre)": "es-MX-JorgeNeural",
    "Dalia (México - Mujer)": "es-MX-DaliaNeural",
    "Álvaro (España - Hombre)": "es-ES-AlvaroNeural",
    "Elvira (España - Mujer)": "es-ES-ElviraNeural",
}

SPOTIFY_CLIENT_ID = "TU_CLIENT_ID"
SPOTIFY_CLIENT_SECRET = "TU_CLIENT_SECRET"
SPOTIFY_REDIRECT_URI = "http://127.0.0.1:8888/callback"

STICKERS_SONIDOS = {}
