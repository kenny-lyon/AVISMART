"""Las pruebas nunca envían correos reales ni tocan la base del sistema.

- El SMTP del .env queda desactivado (load_dotenv no sobreescribe lo que ya está en el entorno).
- La base global (la que prepara app.main al importarse) es un SQLite temporal, aunque el .env apunte a otra.
- Cada prueba crea su propia base con tests.motor.motor_prueba(): SQLite en memoria, o PostgreSQL si se define
  AVISMART_PRUEBAS_PG=postgresql+psycopg://usuario:clave@127.0.0.1:55432/base_de_pruebas (se borra entera).
"""
import os
import tempfile
from pathlib import Path

os.environ["SMTP_HOST"] = ""
os.environ["DATABASE_URL"] = f"sqlite:///{Path(tempfile.mkdtemp(prefix='avismart_pruebas_')) / 'avismart.db'}"
