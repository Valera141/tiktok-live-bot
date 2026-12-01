import json
import os
import re

DICCIONARIO_PATH = "diccionario_tts.json"

DICCIONARIO_DEFAULT = {
    "q": "que",
    "k": "que",
    "xq": "porque",
    "pq": "porque",
    "porq": "porque",
    "tqm": "te quiero mucho",
    "tkm": "te quiero mucho",
    "ntp": "no te preocupes",
    "vdd": "verdad",
    "dnd": "donde",
    "tbn": "también",
    "tmb": "también",
    "bn": "bien",
    "msj": "mensaje",
    "md": "mensaje directo",
    "dm": "mensaje directo",
    "pls": "por favor",
    "plis": "por favor",
    "porfa": "por favor",
    "porfis": "por favor",
    "grax": "gracias",
    "thx": "gracias",
    "gn": "buenas noches",
    "gm": "buenos días",
    "bb": "bebé",
    "gg": "yi yi",
    "wp": "bien jugado",
    "nt": "buen intento",
    "ez": "fácil",
    "op": "rotísimo",
    "nerf": "nerfeo",
    "buff": "bufeo",
    "lag": "lag",
    "ping": "ping",
    "fps": "efe pe ese",
    "stream": "estrím",
    "streamer": "estrímer",
    "live": "laiv",
    "clip": "clip",
    "ban": "ban",
    "mod": "moderador",
    "mods": "moderadores",
    "sub": "suscriptor",
    "subs": "suscriptores",
    "bot": "bot",
    "afk": "ausente",
    "brb": "ya vuelvo",
    "omg": "oh por dios",
    "wtf": "qué rayos",
    "idk": "no sé",
    "btw": "por cierto",
    "xd": "equis de",
    "uwu": "u wu",
    "owo": "o wo",
    "pov": "punto de vista",
    "random": "rándom",
    "crush": "crosh",
    "skin": "esquin",
    "skins": "esquins",
    "loot": "lut",
    "spawn": "espáun",
    "rank": "ranc",
    "ranked": "ránqued",
    "pvp": "pe ve pe",
    "hp": "vida",
    "npc": "ene pe ce",
    "tryhard": "tráijard",
    "camper": "cámper",
    "hacker": "jáquer",
    "spam": "espam",
}

_RE_EMOJIS = re.compile(
    "["
    "\U0001F600-\U0001F64F"
    "\U0001F300-\U0001F5FF"
    "\U0001F680-\U0001F6FF"
    "\U0001F1E0-\U0001F1FF"
    "\U00002700-\U000027BF"
    "\U0001F900-\U0001F9FF"
    "\U0001FA70-\U0001FAFF"
    "\U00002600-\U000026FF"
    "\U00002300-\U000023FF"
    "\u200d\ufe0f"
    "]+",
    flags=re.UNICODE,
)


class TTSNormalizer:
    def __init__(self, path: str = DICCIONARIO_PATH):
        self.path = path
        self.diccionario = self._cargar_diccionario()

    def _cargar_diccionario(self) -> dict[str, str]:
        if not os.path.exists(self.path):
            try:
                with open(self.path, "w", encoding="utf-8") as f:
                    json.dump(DICCIONARIO_DEFAULT, f, indent=2, ensure_ascii=False)
            except Exception:
                pass
            return dict(DICCIONARIO_DEFAULT)

        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            merged = dict(DICCIONARIO_DEFAULT)
            merged.update({str(k).lower(): str(v) for k, v in data.items()})
            return merged
        except Exception:
            return dict(DICCIONARIO_DEFAULT)

    def limpiar_nombre_usuario(self, nickname: str) -> str:
        if not nickname:
            return "Alguien"

        # Quitar emojis y símbolos decorativos
        limpio = _RE_EMOJIS.sub(" ", nickname)
        limpio = re.sub(r"[._\-|•★☆💎🐰❄️🦋]+", " ", limpio)
        # Quitar bloques de 3 o más dígitos seguidos (ej. user98432 -> user)
        limpio = re.sub(r"\d{3,}", "", limpio)
        # Quitar caracteres raros dejando letras, números cortos y acentos
        limpio = re.sub(r"[^0-9A-Za-zÁÉÍÓÚáéíóúÑñÜü\s]", "", limpio)
        limpio = re.sub(r"\s+", " ", limpio).strip()

        if len(limpio) < 2:
            return "Un espectador"

        # Limitar a máximo 3 palabras para no leer nombres kilométricos
        palabras = limpio.split()[:3]
        return " ".join(palabras)

    def normalizar_mensaje(self, texto: str, ignorar_emojis: bool = True) -> str:
        if not texto:
            return ""

        res = texto.strip()

        # 1. Reemplazar enlaces por palabra natural
        res = re.sub(r"https?://\S+|www\.\S+", "un enlace", res, flags=re.IGNORECASE)

        # 2. Quitar emojis si está activo
        if ignorar_emojis:
            res = _RE_EMOJIS.sub(" ", res)

        # 3. Convertir risas escritas en sílabas naturales ("jajajajaja" -> "ja ja ja")
        res = re.sub(r"\b(?:ja){2,}j?\b", "ja ja ja", res, flags=re.IGNORECASE)
        res = re.sub(r"\b(?:je){2,}j?\b", "je je je", res, flags=re.IGNORECASE)
        res = re.sub(r"\b(?:ji){2,}j?\b", "ji ji ji", res, flags=re.IGNORECASE)
        res = re.sub(r"\b(?:ha){2,}h?\b", "ja ja ja", res, flags=re.IGNORECASE)

        # 4. Reducir letras repetidas exageradas ("holaaaaaa" -> "holaa", "nooooo" -> "noo")
        res = re.sub(r"([a-záéíóúñ])\1{2,}", r"\1\1", res, flags=re.IGNORECASE)

        # 5. Reducir signos repetidos ("????" -> "?", "!!!!" -> "!")
        res = re.sub(r"\?{2,}", "?", res)
        res = re.sub(r"!{2,}", "!", res)
        res = re.sub(r"\.{3,}", "...", res)

        # 6. Aplicar diccionario palabra por palabra respetando puntuación pegada
        tokens = res.split()
        procesados = []
        for token in tokens:
            m = re.match(r"^([^\wÁÉÍÓÚáéíóúÑñ]*)([\wÁÉÍÓÚáéíóúÑñ]+)([^\wÁÉÍÓÚáéíóúÑñ]*)$", token)
            if m:
                pref, palabra, suf = m.groups()
                reemplazo = self.diccionario.get(palabra.lower())
                if reemplazo:
                    procesados.append(f"{pref}{reemplazo}{suf}")
                else:
                    procesados.append(token)
            else:
                procesados.append(token)

        res = " ".join(procesados)
        res = re.sub(r"\s+", " ", res).strip()

        # 7. Asegurar cierre con puntuación para entonación natural
        if res and res[-1] not in ".!?":
            res += "."

        return res

    def formatear_lectura_chat(self, nickname: str, mensaje: str, ignorar_emojis: bool = True) -> str:
        msg_limpio = self.normalizar_mensaje(mensaje, ignorar_emojis=ignorar_emojis)
        if not msg_limpio:
            return ""
        nombre_limpio = self.limpiar_nombre_usuario(nickname)
        return f"{nombre_limpio}, dice: {msg_limpio}"