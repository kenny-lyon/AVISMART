"""Muestra los chats que escribieron al bot, para saber qué poner en TELEGRAM_CHAT_ID.

Uso, desde backend (con TELEGRAM_BOT_TOKEN ya puesto en .env):
    .venv\\Scripts\\python.exe -m app.telegram_chat

Antes, escribe cualquier mensaje al bot (o, en un grupo, agrega el bot y escribe en el grupo).
Solo lee: no marca los mensajes como leídos, así que no interfiere con la vinculación de los clientes.
"""
from .notifications import _llamar, bot_configurado, usuario_bot


def main() -> int:
    if not bot_configurado():
        print("Falta TELEGRAM_BOT_TOKEN en backend/.env (el token que entrega @BotFather).")
        return 1
    bot = usuario_bot()
    if not bot:
        print("Telegram no aceptó el token. Revisa que esté completo, sin espacios ni comillas.")
        return 1
    print(f"Bot conectado: @{bot}\n")
    ok, actualizaciones = _llamar("getUpdates", {"allowed_updates": ["message", "channel_post", "my_chat_member"], "limit": 100})
    if not ok:
        print(f"No se pudo consultar Telegram: {actualizaciones}")
        return 1
    chats: dict[str, str] = {}
    for actualizacion in actualizaciones or []:
        for clave in ("message", "channel_post", "my_chat_member"):
            chat = (actualizacion.get(clave) or {}).get("chat")
            if chat:
                nombre = chat.get("title") or " ".join(x for x in (chat.get("first_name"), chat.get("last_name")) if x) or chat.get("username") or ""
                tipo = {"private": "chat personal", "group": "grupo", "supergroup": "grupo", "channel": "canal"}.get(chat.get("type"), chat.get("type"))
                chats[str(chat.get("id"))] = f"{nombre} ({tipo})"
    if not chats:
        print(f"Aún no hay mensajes. Escribe «hola» a @{bot} en Telegram (o en el grupo donde lo agregaste) y vuelve a correr este comando.")
        return 1
    print("Chats que escribieron al bot (últimas 24 horas):")
    for chat_id, descripcion in chats.items():
        print(f"  TELEGRAM_CHAT_ID={chat_id}    <- {descripcion}")
    print("\nCopia la línea del chat de la plataforma en backend/.env y reinicia AviSmart.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
