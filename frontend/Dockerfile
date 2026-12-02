# Web de AviSmart: compila la aplicación y la sirve con Caddy (HTTPS automático). Ver despliegue/Caddyfile.
FROM node:22-alpine AS compilar
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM caddy:2.10-alpine
COPY --from=compilar /web/dist /srv
