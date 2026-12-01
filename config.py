import os

os.environ["WHITELIST_AUTHENTICATED_SESSION_ID_HOST"] = "api.eulerstream.com"

USUARIO_DEFAULT = "@yuviochoaa"
IDC_DEFAULT = "alisg"
MAX_COLA_TTS = 5
SEGUNDOS_GRACIA_INICIO = 2.0

VOCES_DISPONIBLES = {
    # --- México ---
    "Dalia (México - Mujer)": ("es-MX-DaliaNeural", "+0Hz"),
    "Jorge (México - Hombre)": ("es-MX-JorgeNeural", "+0Hz"),

    # --- Multilingüe HD (Mejor pronunciación inglés/español) ---
    "Ximena HD (Multilingüe - Mujer)": ("es-ES-XimenaMultilingualNeural", "+0Hz"),
    "Ava HD (Multilingüe - Mujer)": ("en-US-AvaMultilingualNeural", "+0Hz"),
    "Andrew HD (Multilingüe - Hombre)": ("en-US-AndrewMultilingualNeural", "+0Hz"),
    "Brian HD (Multilingüe - Hombre)": ("en-US-BrianMultilingualNeural", "+0Hz"),

    # --- Efectos / Personajes (usando pitch) ---
    "Ardilla / Aguda (México)": ("es-MX-DaliaNeural", "+32Hz"),
    "Niño / Chibi (México)": ("es-MX-JorgeNeural", "+26Hz"),
    "Voz Grave / Locutor (México)": ("es-MX-JorgeNeural", "-20Hz"),
    "Ultratumba / Villano (México)": ("es-MX-JorgeNeural", "-35Hz"),
    "Chica Anime / Kawaii (Colombia)": ("es-CO-SalomeNeural", "+24Hz"),

    # --- Latinoamérica ---
    "Salomé (Colombia - Mujer)": ("es-CO-SalomeNeural", "+0Hz"),
    "Gonzalo (Colombia - Hombre)": ("es-CO-GonzaloNeural", "+0Hz"),
    "Elena (Argentina - Mujer)": ("es-AR-ElenaNeural", "+0Hz"),
    "Tomás (Argentina - Hombre)": ("es-AR-TomasNeural", "+0Hz"),
    "Catalina (Chile - Mujer)": ("es-CL-CatalinaNeural", "+0Hz"),
    "Lorenzo (Chile - Hombre)": ("es-CL-LorenzoNeural", "+0Hz"),
    "Camila (Perú - Mujer)": ("es-PE-CamilaNeural", "+0Hz"),
    "Alex (Perú - Hombre)": ("es-PE-AlexNeural", "+0Hz"),
    "Paola (Venezuela - Mujer)": ("es-VE-PaolaNeural", "+0Hz"),
    "Sebastián (Venezuela - Hombre)": ("es-VE-SebastianNeural", "+0Hz"),
    "Paloma (EE.UU. Latino - Mujer)": ("es-US-PalomaNeural", "+0Hz"),
    "Alonso (EE.UU. Latino - Hombre)": ("es-US-AlonsoNeural", "+0Hz"),

    # --- España ---
    "Elvira (España - Mujer)": ("es-ES-ElviraNeural", "+0Hz"),
    "Álvaro (España - Hombre)": ("es-ES-AlvaroNeural", "+0Hz"),
    "Ximena (España - Mujer 2)": ("es-ES-XimenaNeural", "+0Hz"),
}

SPOTIFY_CLIENT_ID = "7e387b7ec0154c819a19b34d75e74d1e"
SPOTIFY_CLIENT_SECRET = "4df76f6ae24947e3b5b0e38ab5f3d4b0"
SPOTIFY_REDIRECT_URI = "http://127.0.0.1:8888/callback"