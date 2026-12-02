"""Crea despliegue/.env a partir de .env.example con las claves generadas al azar (no se muestran).

    python crear_env.py

No reemplaza un .env existente. Después se edita .env para poner DOMINIO y, si se usan, correo, Turnstile y Telegram.
"""
import secrets
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CLAVES = ("POSTGRES_PASSWORD", "AVISMART_JWT_SECRET")


def main() -> int:
    destino = AQUI / ".env"
    if destino.exists():
        print(".env ya existe: no se cambia (las claves de una base en uso no deben cambiar).")
        return 1
    lineas = []
    for linea in (AQUI / ".env.example").read_text(encoding="utf-8").splitlines():
        nombre = linea.split("=", 1)[0]
        lineas.append(f"{nombre}={secrets.token_urlsafe(32)}" if nombre in CLAVES and linea.strip() == f"{nombre}=" else linea)
    destino.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    try:
        destino.chmod(0o600)  # solo el dueño puede leerlo (en Linux)
    except OSError:
        pass
    print("Listo: .env creado con claves al azar. Edita DOMINIO (y correo, Turnstile y Telegram si los usas).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
