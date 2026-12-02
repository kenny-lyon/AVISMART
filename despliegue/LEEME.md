# AviSmart en un servidor (Docker)

Un solo paquete con tres partes:

| Servicio | Qué hace |
|---|---|
| `web` | Caddy: la aplicación compilada y **HTTPS automático** (Let's Encrypt, se renueva solo). Recibe en los puertos 80 y 443. |
| `api` | El sistema (FastAPI, 2 procesos). Al encender pone la base al día (migraciones) y hace la copia de seguridad del día. |
| `db` | PostgreSQL 17. No se publica hacia afuera: solo la API la ve. |

Los datos quedan en volúmenes de Docker (base, evidencias, certificados) y las copias de seguridad en una carpeta del servidor (`CARPETA_RESPALDOS`, por defecto `despliegue/respaldos`).

## Requisitos

- Servidor Linux con Docker y Docker Compose (por ejemplo Ubuntu 24.04; 2 GB de RAM y 20 GB de disco alcanzan para empezar).
- Un dominio cuyo registro DNS **A** apunte a la IP del servidor, y los puertos **80 y 443** abiertos.
- Las carpetas `backend/`, `frontend/` y `despliegue/` del proyecto en el servidor.

## Primera instalación

```bash
cd despliegue
python3 crear_env.py              # crea .env con las claves al azar (no las muestra)
nano .env                         # DOMINIO; y si se usan: correo (SMTP), Turnstile, Telegram
docker compose up -d --build      # la primera vez tarda unos minutos
docker compose ps                 # los tres servicios deben decir «healthy» / «running»
```

Crear la cuenta del equipo AviSmart (muestra una clave temporal una sola vez; al entrar pide cambiarla):

```bash
docker compose exec api python -m app.bootstrap_admin --nombre "Equipo AviSmart" --email equipo@tudominio.pe
```

Entrar a `https://DOMINIO`. El certificado tarda unos segundos la primera vez.

## Traer los datos de la PC (SQLite)

Con la base vacía recién creada, antes de empezar a usarla:

```bash
# 1. Copiar al servidor backend/avismart.db (de la PC, con AviSmart apagado) dentro de despliegue/respaldos/
# 2. Pasar los datos (copia todo en una sola transacción y compara las filas de cada tabla)
docker compose stop api web
docker compose run --rm api python -m app.pasar_a_postgresql --origen /datos/respaldos/avismart.db
# 3. Las evidencias (fotos y guías): copiar la carpeta backend/adjuntos de la PC
docker compose cp ruta/a/adjuntos/. api:/datos/adjuntos/
docker compose up -d
```

## Copias de seguridad

- **Automáticas:** una por día en `respaldos/diarios/` (se guardan las últimas `AVISMART_RESPALDOS_DIAS`). Cada `.zip` trae la base (`avismart.sql`) y las evidencias.
- **Manual:** desde la aplicación (Cuentas de plataforma → Copias de seguridad) o `docker compose exec api python -m app.respaldo`.
- **Fuera del servidor:** copiar la carpeta `respaldos/` a otro lugar con regularidad (otro disco, la nube). Una copia que solo vive en el servidor no protege si el servidor se pierde.

Restaurar (guarda antes el estado actual como `…_antes_restaurar.zip`):

```bash
docker compose stop api web
docker compose run --rm api python -m app.restaurar_respaldo /datos/respaldos/diarios/avismart_AAAAMMDD_HHMMSS_diario.zip --si
docker compose up -d
```

## Actualizar a una versión nueva

```bash
docker compose exec api python -m app.respaldo     # copia antes de actualizar
# reemplazar backend/ y frontend/ por la versión nueva
docker compose up -d --build                        # las migraciones se aplican solas al encender
```

Los navegadores reciben la versión nueva solos (la aplicación sin señal se actualiza con ella).

## Comandos útiles

```bash
docker compose logs -f api       # lo que hace el sistema
docker compose restart api       # reiniciar solo el sistema
docker compose down              # apagar (los datos se conservan)
```

`docker compose down -v` **borra** la base y las evidencias: no usarlo en producción.

## Notas

- `.env` tiene las claves: no compartirlo ni subirlo a un repositorio (ya está en `.gitignore`). Si se pierde `POSTGRES_PASSWORD`, la API no puede entrar a la base.
- Para probar en una PC: `DOMINIO=localhost` (certificado local; el navegador muestra un aviso) y, si los puertos 80/443 están ocupados, `PUERTO_HTTP` y `PUERTO_HTTPS`.
- La hora del sistema es la de `ZONA_HORARIA` (America/Lima): define el «día» del registro diario.
