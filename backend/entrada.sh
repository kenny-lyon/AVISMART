#!/bin/sh
# Las carpetas de datos pueden venir del servidor (copias de seguridad) o llenarse con «docker compose cp»
# (evidencias): quedan a nombre de root. Solo se corrige lo que no es de «avismart» y luego se dejan los privilegios.
set -e
if [ "$(id -u)" = "0" ]; then
    find /datos ! -user avismart -exec chown avismart:avismart {} + 2>/dev/null || true
    exec setpriv --reuid=avismart --regid=avismart --init-groups "$@"
fi
exec "$@"
