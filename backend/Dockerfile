# API de AviSmart (FastAPI). Se usa con despliegue/docker-compose.yml.
FROM python:3.12-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# pg_dump y psql (PostgreSQL 17, igual que la base) para las copias de seguridad; tzdata para la hora de Perú (TZ).
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY alembic.ini ./
COPY migraciones ./migraciones
COPY app ./app

# Datos que no viven en la base: evidencias (fotos y guías) y copias de seguridad (volúmenes del compose).
RUN useradd --create-home --uid 10001 avismart \
    && mkdir -p /datos/adjuntos /datos/respaldos \
    && chown -R avismart:avismart /datos
ENV AVISMART_ADJUNTOS=/datos/adjuntos \
    AVISMART_RESPALDOS=/datos/respaldos
# Arranca como root solo para ajustar los permisos de /datos y enseguida corre como «avismart».
COPY --chmod=755 entrada.sh /usr/local/bin/entrada.sh
ENTRYPOINT ["/usr/local/bin/entrada.sh"]

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/salud', timeout=4)"
# AVISMART_PROCESOS: procesos del servidor (2 alcanza para varias granjas; subir con más núcleos).
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${AVISMART_PROCESOS:-2}"]
