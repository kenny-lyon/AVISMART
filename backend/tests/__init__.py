"""Las pruebas nunca envían correos ni mensajes de Telegram reales, ni tocan la base del sistema.

- El SMTP y el bot de Telegram del .env quedan desactivados (load_dotenv no sobreescribe lo que ya está en
  el entorno). Las pruebas de Telegram ponen su propio token falso y simulan el envío.
- La base global (la que prepara app.main al importarse) es un SQLite temporal, aunque el .env apunte a otra.
- Cada prueba crea su propia base con tests.motor.motor_prueba(): SQLite en memoria, o PostgreSQL si se define
  AVISMART_PRUEBAS_PG=postgresql+psycopg://usuario:clave@127.0.0.1:55432/base_de_pruebas (se borra entera).
"""
import os
import tempfile
from pathlib import Path

os.environ["SMTP_HOST"] = ""
os.environ["TELEGRAM_BOT_TOKEN"] = ""
os.environ["TELEGRAM_CHAT_ID"] = ""
os.environ["DATABASE_URL"] = f"sqlite:///{Path(tempfile.mkdtemp(prefix='avismart_pruebas_')) / 'avismart.db'}"
