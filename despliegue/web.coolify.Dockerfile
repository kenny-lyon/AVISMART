# Web de AviSmart para Coolify: compila la aplicación y la sirve con Caddy solo por HTTP (Coolify pone el HTTPS).
# El Caddyfile va dentro de la imagen: en Coolify un archivo montado desde el repositorio puede llegar vacío.
# Contexto: la raíz del repositorio (lo que entra lo fija web.coolify.Dockerfile.dockerignore).
FROM node:22-alpine AS compilar
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM caddy:2.10-alpine
COPY --from=compilar /web/dist /srv
COPY despliegue/Caddyfile.coolify /etc/caddy/Caddyfile
EXPOSE 80
