import asyncio
import io
import time
from collections import deque
import edge_tts
import pygame
import emoji
from TikTokLive import TikTokLiveClient
from TikTokLive.events import ConnectEvent, CommentEvent, DisconnectEvent
from TikTokLive.client.errors import UserOfflineError

USUARIO_OBJETIVO = "@soy_paolita7"
VOZ = "es-MX-JorgeNeural"
VELOCIDAD = "+15%"  # Ajusta entre "+0%" (normal) y "+25%" (más rápido)

client: TikTokLiveClient = TikTokLiveClient(unique_id=USUARIO_OBJETIVO)
# Limita la cola a 5 mensajes para evitar retrasos acumulados si hay mucho spam
cola_comentarios: asyncio.Queue = asyncio.Queue(maxsize=5)

# Control de tiempo y duplicados
tiempo_inicio = 0.0
mensajes_recientes = deque(maxlen=30)
trabajador_iniciado = False

pygame.mixer.init()

def limpiar_emojis(texto: str) -> str:
    sin_emojis = emoji.replace_emoji(texto, replace="")
    return " ".join(sin_emojis.split())

async def hablar(texto: str):
    # Genera el audio en memoria RAM sin tocar el disco duro
    comunicador = edge_tts.Communicate(texto, VOZ, rate=VELOCIDAD)
    buffer_audio = io.BytesIO()

    async for chunk in comunicador.stream():
        if chunk["type"] == "audio":
            buffer_audio.write(chunk["data"])

    buffer_audio.seek(0)
    pygame.mixer.music.load(buffer_audio, "mp3")
    pygame.mixer.music.play()

    while pygame.mixer.music.get_busy():
        await asyncio.sleep(0.05)

async def trabajador_voz():
    while True:
        texto = await cola_comentarios.get()
        try:
            await hablar(texto)
        except Exception as e:
            print(f"[!] Error al reproducir voz: {e}")
        finally:
            cola_comentarios.task_done()

@client.on(ConnectEvent)
async def on_connect(event: ConnectEvent):
    global tiempo_inicio, trabajador_iniciado
    tiempo_inicio = time.time()
    print(f"[+] Conectado al Live de @{event.unique_id} (Room ID: {client.room_id})")

    if not trabajador_iniciado:
        asyncio.create_task(trabajador_voz())
        trabajador_iniciado = True

@client.on(CommentEvent)
async def on_comment(event: CommentEvent):
    # 1. Ignora el historial inicial que TikTok manda en los primeros 2 segundos al conectar
    if time.time() - tiempo_inicio < 2.0:
        return

    usuario = event.user.nickname
    comentario_original = event.comment

    # 2. Evita leer duplicados si TikTok reenvía el mismo paquete
    clave_unica = f"{event.user.unique_id}:{comentario_original}"
    if clave_unica in mensajes_recientes:
        return
    mensajes_recientes.append(clave_unica)

    print(f"{usuario}: {comentario_original}")

    texto_limpio = limpiar_emojis(comentario_original)
    if not texto_limpio:
        return

    # 3. Si la cola está llena, descarta el comentario más viejo para mantener tiempo real
    if cola_comentarios.full():
        try:
            cola_comentarios.get_nowait()
            cola_comentarios.task_done()
        except asyncio.QueueEmpty:
            pass

    await cola_comentarios.put(texto_limpio)

@client.on(DisconnectEvent)
async def on_disconnect(event: DisconnectEvent):
    print("[-] Transmisión finalizada o desconectada.")

if __name__ == "__main__":
    try:
        print(f"Intentando conectar a {USUARIO_OBJETIVO}...")
        client.run()
    except UserOfflineError:
        print(f"[!] {USUARIO_OBJETIVO} no está transmitiendo en vivo en este momento.")
    except Exception as e:
        print(f"[!] Error inesperado: {e}")