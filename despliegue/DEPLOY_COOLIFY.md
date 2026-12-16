# AviSmart en Coolify

Guía para publicar AviSmart en un VPS con Coolify. Usa `despliegue/docker-compose.coolify.yml`; el despliegue para un servidor propio sin Coolify sigue en [LEEME.md](LEEME.md).

| Servicio | Qué hace | Puerto interno | Dominio |
|---|---|---|---|
| `web` | Caddy: la aplicación compilada y `/api` hacia la API. Solo HTTP; el HTTPS lo pone Coolify. | 80 | **Sí** |
| `api` | El sistema (FastAPI). Al encender crea las tablas y aplica las migraciones. | 8000 | No |
| `db` | PostgreSQL 17. Solo la ve la API. | 5432 | No |

Ningún servicio publica puertos en el VPS ni tiene `container_name` fijo: no choca con otros proyectos del servidor.

## Antes de empezar

- Coolify instalado en el VPS, con los puertos **80 y 443** abiertos en el firewall (los usa el proxy de Coolify).
- 2 GB de RAM y 20 GB de disco alcanzan para empezar.
- El código subido a GitHub (repositorio `AVISMART`, rama `main`). Coolify construye desde ahí: lo que no está en GitHub no llega al servidor.

## 1. Crear la aplicación

1. **Projects** → elegir o crear un proyecto → **+ New** → **Resource**.
2. Origen:
   - repositorio privado → **Private Repository (with GitHub App)** y autorizar el repositorio;
   - repositorio público → **Public Repository** y pegar su URL.
3. Rama: `main`.
4. **Build Pack: `Docker Compose`** (no «Dockerfile» ni «Nixpacks»: son tres servicios).
5. **Base Directory:** `/despliegue`
6. **Docker Compose Location:** `/docker-compose.coolify.yml`
7. **Continue**. Coolify lee el compose y muestra los servicios `db`, `api` y `web`.

> La ruta del compose es relativa a la Base Directory. Así los `../backend` y `..` del compose apuntan a las carpetas correctas del repositorio.

## 2. Base de datos

**No se crea una base aparte en Coolify.** PostgreSQL 17 viene en el mismo compose (servicio `db`), en la red interna y con su volumen. La API arma la conexión sola a partir de `POSTGRES_PASSWORD`; no hay datos de conexión que copiar.

(Si algún día se quiere una base administrada por Coolify, tiene que ser PostgreSQL **17**, porque las copias de seguridad del sistema usan `pg_dump` 17, y hay que cambiar `DATABASE_URL` en el compose.)

## 3. Variables de entorno

En la aplicación → **Environment Variables** → **Developer view**, pegar las variables (una por línea, `NOMBRE=valor`) y guardar.

### Obligatorias

Sin estas el despliegue se detiene con `required variable … is missing a value`.

| Variable | Ejemplo | Nota |
|---|---|---|
| `POSTGRES_PASSWORD` | `9f2c…` (64 caracteres hex) | Clave de la base. **Solo letras y números**: va dentro de una URL. |
| `AVISMART_JWT_SECRET` | `4b7e…` (96 caracteres hex) | Firma las sesiones. Si cambia, todos deben volver a entrar. |
| `AVISMART_URL_PUBLICA` | `https://avismart.midominio.pe` | La misma dirección del dominio del paso 4, con `https://` y sin `/` al final. Se usa en los enlaces de los correos. |

Generar las claves en el VPS o en cualquier terminal:

```bash
openssl rand -hex 32   # POSTGRES_PASSWORD
openssl rand -hex 48   # AVISMART_JWT_SECRET
```

**No cambiar `POSTGRES_PASSWORD` después del primer despliegue:** la base queda creada con esa clave y la API no podría entrar.

### Opcionales (secretos)

Vacías, la función correspondiente queda apagada.

| Variable | Ejemplo | Para qué |
|---|---|---|
| `SMTP_HOST` | `smtp.gmail.com` | Correos (recuperar clave, alertas, avisos). |
| `SMTP_USER` | `avisos@midominio.pe` | |
| `SMTP_PASSWORD` | clave de aplicación del correo | |
| `SMTP_FROM` | `AviSmart <avisos@midominio.pe>` | Remitente que ven los usuarios. |
| `TURNSTILE_SITE_KEY` | `0x4AAAA…` | Captcha de Cloudflare en el formulario de contacto. |
| `TURNSTILE_SECRET_KEY` | `0x4AAAA…` | |
| `TELEGRAM_BOT_TOKEN` | `123456:ABC…` | Bot de Telegram. |
| `TELEGRAM_CHAT_ID` | `-100123…` | |

### Opcionales (ajustes, ya tienen valor)

| Variable | Por defecto | Para qué |
|---|---|---|
| `SMTP_PORT` | `587` | Puerto del servidor de correo. |
| `AVISMART_PROCESOS` | `2` | Procesos de la API; subir si el VPS tiene más núcleos. |
| `AVISMART_RESPALDO_AUTOMATICO` | `true` | Copia de seguridad diaria. |
| `AVISMART_RESPALDOS_DIAS` | `14` | Copias diarias que se guardan. |
| `AVISMART_RESPALDO_FOTOS_CAMARA` | `false` | Incluir las fotos de cámara en la copia. |
| `AVISMART_VERIFICAR_DNS` | `true` | Revisa que el dominio de un correo exista al registrarse. |
| `AVISMART_TELEFONO_EMERGENCIA` | vacío | Teléfono que se muestra en las alertas graves. |
| `AVISMART_DEMO_DIARIA` | `true` | Servidor de demostración: la demo se crea y se rehace sola cada día (ver paso 7). Para clientes reales, `false`. |
| `ZONA_HORARIA` | `America/Lima` | Define el «día» del registro diario. |

Ya están fijas en el compose, no se agregan: `AVISMART_DEV=false`, `AVISMART_DEMO=false`, `DATABASE_URL` y `AVISMART_PROXIES_CONFIABLES`.

## 4. Dominio y HTTPS

El dominio se pone **solo en el servicio `web`**. En la configuración de la aplicación, en la lista de servicios, campo **Domains** de `web`. `api` y `db` quedan sin dominio.

El contenedor `web` escucha en el puerto 80, que es el que Coolify usa por defecto: no hace falta agregar `:80` al dominio.

### Opción A: dominio temporal de Coolify

1. En `web` → **Generate Domain**. Coolify crea algo como `http://web-abc123.203.0.113.10.sslip.io`.
2. Para HTTPS, cambiar `http://` por `https://` en ese campo y guardar.
3. Poner la misma dirección (con `https://`) en `AVISMART_URL_PUBLICA`.

Sirve para probar. Para clientes conviene un dominio propio: el temporal cambia si cambia la IP del VPS.

### Opción B: dominio propio

1. En el proveedor del dominio (o en Cloudflare), crear un registro DNS:

   | Tipo | Nombre | Valor |
   |---|---|---|
   | `A` | `avismart` (o `@` para el dominio raíz) | IP pública del VPS |

   Con Cloudflare: dejar la nube **gris** (solo DNS) hasta que el certificado esté emitido.
2. Esperar a que el registro responda con la IP del VPS (`nslookup avismart.midominio.pe`).
3. En `web` → **Domains**: `https://avismart.midominio.pe` y guardar.
4. Poner la misma dirección en `AVISMART_URL_PUBLICA`.

### Cómo se activa HTTPS

Escribir el dominio con **`https://`** basta: el proxy de Coolify pide el certificado a Let's Encrypt en el primer despliegue y lo renueva solo, y redirige `http://` a `https://`. Para que funcione, el registro A debe apuntar al VPS y los puertos 80 y 443 deben estar abiertos.

Si se usa Turnstile, agregar el dominio (también el temporal, si se usa) en Cloudflare → Turnstile → el widget → **Hostnames**; si no, el captcha falla.

## 5. Volúmenes persistentes

Ya están declarados en el compose y Coolify los crea solo (aparecen en **Persistent Storage**, con un prefijo propio de la aplicación):

| Volumen | Dentro del contenedor | Qué guarda |
|---|---|---|
| `avismart-base` | `db:/var/lib/postgresql/data` | La base de datos. |
| `avismart-adjuntos` | `api:/datos/adjuntos` | Fotos y guías subidas (evidencias). |
| `avismart-respaldos` | `api:/datos/respaldos` | Copias de seguridad diarias y manuales. |

No hay que agregar nada más. **No borrar estos volúmenes** ni marcar «Delete volumes» al eliminar la aplicación: se pierden los datos.

## 6. Desplegar

1. **Deploy**. La primera vez tarda varios minutos (compila la web e instala la API).
2. En **Logs**, los tres servicios deben quedar `healthy`: primero `db`, luego `api` (espera a la base) y al final `web` (espera a la API).
3. Abrir el dominio. `https://DOMINIO/api/salud` debe responder `{"ok":true,"nombre":"AviSmart"}`.

## 7. La primera vez

**No hay scripts SQL que correr.** Al encender, la API crea las tablas y aplica las migraciones (Alembic) sola, también en cada versión nueva.

### Demostración lista sola (por defecto)

Con `AVISMART_DEMO_DIARIA=true` (el valor por defecto de este compose) **no hay que abrir ninguna terminal**:

- En el primer despliegue, sobre la base vacía, la API crea la organización «Demostración» con sus tres cuentas y la campaña completa. Tarda unos segundos después de que `api` queda `healthy`.
- Cada día, pasada la medianoche (hora de `ZONA_HORARIA`), la demostración se rehace sola con las fechas de ese día: el lote del Galpón 01 en el día 40, la saca en 2 días y **el registro de hoy pendiente** para hacerlo en vivo. Todo lo que se haya cambiado en la demostración ese día se descarta.
- Un reinicio o un despliegue nuevo no la rehace si ya se hizo ese día.

| Cuenta | Clave |
|---|---|
| `productor@avismart.local` | `avismart123` |
| `operario@avismart.local` | `avismart123` |
| `veterinario@avismart.local` | `avismart123` |

Solo toca la organización «Demostración»: las demás cuentas y clientes no se modifican. Son cuentas con clave conocida: en un servidor para clientes reales, poner `AVISMART_DEMO_DIARIA=false`.

Los pasos a) y b) de abajo solo hacen falta para usar AviSmart con clientes reales.

### a) (Opcional) Traer los datos de la PC

Solo si se quiere empezar con los datos de la PC. Requiere `AVISMART_DEMO_DIARIA=false` **desde el primer despliegue** (si no, la demostración llena la base y la copia se niega). **Hacerlo antes del paso b**: la copia exige una base sin datos.

```bash
# En la PC, con AviSmart apagado: subir la base y las evidencias al VPS
scp backend/avismart.db usuario@IP_DEL_VPS:/tmp/
scp -r backend/adjuntos usuario@IP_DEL_VPS:/tmp/adjuntos

# En el VPS: ubicar el contenedor de la API (el nombre lo pone Coolify)
docker ps --format '{{.Names}}' | grep api
API=nombre-que-salió

docker cp /tmp/avismart.db "$API":/datos/respaldos/avismart.db
docker exec "$API" python -m app.pasar_a_postgresql --origen /datos/respaldos/avismart.db
docker cp /tmp/adjuntos/. "$API":/datos/adjuntos/
docker restart "$API"          # al encender corrige los permisos de las evidencias
rm -r /tmp/avismart.db /tmp/adjuntos
```

La copia se hace en una sola transacción y compara las filas de cada tabla: si algo falla, la base queda como estaba.

### b) Crear la cuenta del equipo AviSmart

En Coolify → la aplicación → **Terminal** → contenedor `api`:

```bash
python -m app.bootstrap_admin --nombre "Equipo AviSmart" --email equipo@midominio.pe
```

Muestra una **clave temporal una sola vez**; al entrar pide cambiarla. (Si se trajeron los datos de la PC, esa cuenta ya existe y este paso no hace falta.)

## 8. Actualizar a una versión nueva

1. Copia antes de actualizar: **Terminal** → `api` → `python -m app.respaldo`.
2. Subir los cambios a `main` en GitHub.
3. **Deploy** (o activar el despliegue automático por webhook en la configuración de la aplicación).

Las migraciones se aplican solas al encender y los navegadores reciben la versión nueva solos.

## 9. Copias de seguridad

- **Automáticas:** una por día en el volumen `avismart-respaldos` (`diarios/`); se guardan las últimas `AVISMART_RESPALDOS_DIAS`. Cada `.zip` trae la base y las evidencias.
- **Manual:** desde la aplicación (Cuentas de plataforma → Copias de seguridad) o `python -m app.respaldo` en la Terminal de `api`.
- **Fuera del VPS:** una copia que solo vive en el servidor no protege si el servidor se pierde. Descargarlas desde la aplicación, o desde el VPS: `docker cp "$API":/datos/respaldos ./respaldos` y llevarlas a otro lugar.

Restaurar (guarda antes el estado actual como `…_antes_restaurar.zip`), desde la Terminal de `api`:

```bash
python -m app.restaurar_respaldo /datos/respaldos/diarios/avismart_AAAAMMDD_HHMMSS_diario.zip --si
```

y luego **Restart** de la aplicación en Coolify.

## 10. IP real de los visitantes

El sistema usa la IP del visitante para frenar intentos repetidos de inicio de sesión y para el historial de accesos. El camino es: visitante → proxy de Coolify → Caddy (`web`) → API.

- Caddy confía en los `X-Forwarded-For` que llegan desde la red interna (el proxy de Coolify) y toma, de derecha a izquierda, la primera IP que no es interna: un visitante no puede inventarse otra IP escribiendo el encabezado.
- Caddy envía a la API **solo esa IP**, y la API solo la cree si la conexión viene de la red interna de Docker.

Comprobación: entrar al sistema y revisar el historial de accesos de la cuenta; debe mostrar la IP pública de quien entró, no una `10.x`, `172.x` ni `192.168.x`.

No activar **Connect To Predefined Network** en la aplicación salvo que haga falta: deja la API en la red compartida con otros proyectos.

## 11. Problemas frecuentes

| Síntoma | Causa probable |
|---|---|
| El despliegue se detiene con `required variable … is missing a value` | Falta una variable obligatoria del paso 3. |
| `api` no llega a `healthy` | Revisar sus Logs. Lo más común: se cambió `POSTGRES_PASSWORD` después del primer despliegue. |
| `502 Bad Gateway` / `no available server` | El dominio está en `api` o `db` en vez de `web`, o `web` todavía no está `healthy`. |
| No se emite el certificado | El registro A no apunta al VPS, el puerto 80 está cerrado o la nube de Cloudflare está naranja. |
| Los enlaces de los correos llevan a otra dirección | `AVISMART_URL_PUBLICA` no coincide con el dominio. |
| El captcha de contacto falla | El dominio no está en los Hostnames del widget de Turnstile. |
| El historial de accesos muestra IPs internas | Se cambió `despliegue/Caddyfile.coolify` o `AVISMART_PROXIES_CONFIABLES`; ver el paso 10. |

## Archivos de este despliegue

| Archivo | Para qué |
|---|---|
| `despliegue/docker-compose.coolify.yml` | Los tres servicios, sus healthchecks, variables y volúmenes. |
| `despliegue/web.coolify.Dockerfile` | Compila la web y la sirve con Caddy (el Caddyfile va dentro de la imagen). |
| `despliegue/web.coolify.Dockerfile.dockerignore` | Solo deja entrar el frontend y el Caddyfile a la imagen. |
| `despliegue/Caddyfile.coolify` | Caddy por HTTP en el 80, confiando en el proxy de Coolify. |
| `backend/Dockerfile` | La API (el mismo que usa el despliegue sin Coolify). |
