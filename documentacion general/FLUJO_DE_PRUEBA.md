# Flujo de prueba de AviSmart por rol

Guía paso a paso para probar el sistema completo, en orden, con datos de prueba y lo que se debe ver en cada paso.

- **Levantar el sistema:** doble clic en `AviSmart/iniciar_avismart.bat`. Corre en segundo plano y abre el login; para apagarlo, `detener_avismart.bat`.
- **Dirección:** `http://127.0.0.1:5173/login`
- **Organización de prueba:** *Demostración*. Clave de todas sus cuentas: `avismart123`
- **Cambiar de rol:** cerrar sesión con el botón ⇥ (abajo a la izquierda) y entrar con la otra cuenta.
- **Datos de demostración:** la organización *Demostración* trae una campaña completa lista para mostrar. Se prepara con un comando que calcula las fechas desde **el día en que se ejecuta**: correrlo el mismo día de la presentación (ver la sección 0).

| Rol | Cuenta |
|---|---|
| Propietario de la plataforma | `superperrito15@gmail.com` (clave propia) |
| Productor | `productor@avismart.local` |
| Operario | `operario@avismart.local` |
| Médico veterinario | `veterinario@avismart.local` |

---

## 0. Preparar la demostración (el día de la presentación)

Con el sistema levantado, en PowerShell:

```powershell
cd D:\UNIVERSIDAD\8vo\TallerSoftwareII\AviSmart\backend
.\.venv\Scripts\python.exe -m app.demo_docente
```

Guarda un respaldo de la base en `backend/respaldos/` y rehace **solo los datos productivos de Demostración**. Las cuentas y los demás clientes no se tocan, y las claves de las cuentas de demostración quedan en `avismart123`. El resultado es este:

| Dónde | Qué queda |
|---|---|
| Empresa | RUC de ejemplo `20604872155` (ficticio) |
| Granja | **Granja avícola Santa Rosa**: Juliaca, San Román, Puno, con su punto en el mapa y registro SENASA `0457-2025-SENASA-PUNO` (ficticio) |
| Galpón 01 (6.000) | Lote **Cobb 500 activo en el día 40** (saca prevista el día 42), de San Fernando: 5.000 recibidos y 40 descartados. Tiene 39 días de registros, clima dos veces al día, 6 vacunas (1 por revisar) y un tratamiento con la carencia cumplida. Alertas: las de los días anteriores atendidas y 2 abiertas, una de ambiente y una de bajas enviadas |
| Galpón 02 (5.000) | Campaña anterior **Ross 308 cerrada** hace 58 días, de Redondos, con su resultado económico y reportes |
| Galpón 03 (5.000) | Libre, para abrir un lote en vivo |
| Revisión de bajas | Bajas del brote (día 24) enviadas por el operario, con dictamen *posible brote* y causa confirmada por el cultivo (colibacilosis). Las de ayer, enviadas por el operario, esperan al veterinario en **Mi bandeja** |
| Registro del día | Historial de correcciones: una del operario dentro de las 24 h (día 38) y una del productor fuera de plazo con su motivo (día 30) |
| Libro de medicamentos | 5 ingresos con su registro SENASA (ficticio), lote del fabricante y vencimiento; uno por vencer y uno vencido |
| Compras y ventas (SUNAT) | Comprobantes de ejemplo en los pollitos, el alimento, los gastos y la venta de la campaña anterior. Quedan **sin comprobante** el sueldo, la última entrega de alimento y las campañas antiguas, para mostrar *Falta comprobante* |
| Comparativo | La campaña anterior y tres más antiguas (Cobb 500, Ross 308 con brote y Hubbard con heladas) |

Los números de las secciones 2 a 5 son los que deja este comando. Se puede volver a correr las veces que haga falta.

---

## 1. Plataforma: de la solicitud al cliente

La plataforma gestiona clientes. No ve datos productivos, salvo cuando entra en **modo soporte** (sección 11).

1. Sin iniciar sesión, abrir la **web pública → Contacto** y enviar una solicitud de prueba:
   - empresa *Avícola Prueba*, nombre propio y un **correo real** (por ejemplo, de Gmail);
   - **Celular (opcional):** `987 654 321`. Un número que no empiece con 9 o no tenga 9 dígitos se rechaza.
2. Aparece **"Revisa tu correo"**. Pulsar **"¿Prefieres hacerlo ahora? Confirmar mi correo"** → **"¡Correo confirmado!"**. Sin confirmar, la solicitud no le llega a la plataforma.
3. Entrar con la cuenta de plataforma. En **Solicitudes**, el número rojo sube en 1 y la solicitud aparece en *Nuevas*. Al abrirla se ven el celular con los enlaces **llamar** y **WhatsApp**.
4. Pulsar **Marcar contactada** → pasa a *Contactadas*.
5. Abrirla y pulsar **Convertir en cliente**: el formulario sale relleno.
   - Para probar el caso "escribió un empleado": cambiar el correo del productor por otro, por ejemplo `dueno.prueba@gmail.com`.
   - Pulsar **Crear cliente** y anotar la **clave temporal del productor** (se muestra una sola vez).
6. Se abre la ficha del cliente.
   - **Debe verse:** si se cambió el productor, el aviso *"Origen: solicitud de … El contacto inicial lo hizo otra persona, no el productor."*
   - La solicitud pasó a la pestaña *Clientes*.
7. **Personal del cliente → + Nueva cuenta**: el rol solo ofrece **Operario** y **Médico veterinario**, porque el productor principal es único. Crear uno de cada uno.
   - Un correo con **ñ** o tildes (por ejemplo, `perezMuñ@gmail.com`) → *"El correo no es válido. Revisa que no tenga espacios, tildes ni ñ"*.
8. Probar **Suspender** y **Reactivar cliente**: mientras está suspendido, sus cuentas no pueden entrar (*"El acceso de tu empresa está suspendido. Comunícate con AviSmart"*).

**Debe verse:**
- Botones de la ficha: **Entrar como soporte** (amarillo) y **Suspender** (rojo).
- Si el cliente está suspendido: **Entrar como soporte**, **Reactivar cliente** y **Eliminar**.

---

## 2. Productor: recorrido por la campaña

Cuenta: `productor@avismart.local`. Se abre el **Panel del lote** de *Galpón 01 · Cobb 500 · día 40*.

1. **Panel del lote.**
   - **Debe verse:** 4.779 aves vivas (181 bajas), mortalidad acumulada **3,65 %**, peso promedio **2.890 g**, conversión **1,58** y EPEF **439**.
   - El gráfico muestra la curva real siguiendo a la esperada de Cobb 500, con un bache en el día 16.
   - **Clima del galpón:** 26,4 °C, fuera del rango de hoy (20–25 °C).
   - Pasar el mouse por los **?** de cada indicador para explicar qué significa.
2. **Alertas** (campana con **1**):
   - Hay **una abierta**: *Ambiente* del día 39 (26,4 °C). Abrirla, escribir "Se abrieron cortinas" y **Marcar atendida**.
   - Pestaña **Atendidas**: el historial de la campaña, cada una con quién la atendió y qué se hizo.
     - *Ambiente* del día 9: noche fría.
     - *Crecimiento* del día 16: pesaje bajo.
     - *Salud* del día 24: 28 bajas y caída del agua del 23 %. Las atendió el veterinario con la necropsia.
3. **Lotes:**
   - *Activos*: el Galpón 01, con su origen (San Fernando) y su recepción.
   - *Cerrados*: la campaña anterior del **Galpón 02 · Ross 308**. **Descargar** → *Reporte de cierre* en **PDF** y en **Excel**.
     - Resultado: 4.332 aves vendidas, 12.456 kg a S/ 6,20.
     - Ingreso **S/ 77.227,20**, costos **S/ 63.513,34**, margen **S/ 13.713,86**.
     - El Excel trae las hojas Cierre, Estándar de la línea, Mortalidad por edad, Bajas por causa, Recepción, Registros diarios (con gráfico), Sanidad y Alertas.
4. **Granjas y galpones:**
   - *Granja avícola Santa Rosa*, en **Juliaca, San Román, Puno**, con el enlace **Cómo llegar**. Al pulsar **Editar** se ve el pin en el mapa.
   - Galpón 01 ocupado, Galpón 02 y Galpón 03 libres.
5. **Alimentación:** el plan del lote con la fase de hoy (**Acabado**) y las variaciones que hizo el veterinario. El productor lo consulta; solo el veterinario lo cambia.
6. **Personal y ajustes:** el operario y el veterinario de la granja. Solo se pueden crear operarios y veterinarios.

---

## 3. Médico veterinario: sanidad y alimento

Cuenta: `veterinario@avismart.local`

1. **Vacunas y tratamientos → Vacunas:** la **Gumboro (intermedia plus)** espera su revisión. Pulsar **Revisar**, escribir "Aplicación conforme" y **Dar conformidad** → pasa a **Conforme**.
2. **Programar vacuna** (lo programa el propio veterinario): *Newcastle La Sota (refuerzo)* con fecha de hoy.
   - **Debe verse:** queda directamente como **Por aplicar**, sin pasar por "Fecha por aprobar".
   - Cuando la propone el productor o el operario, en cambio, sí espera la aprobación.
3. **Indicar tratamiento** (receta del veterinario), con estos datos:
   - *Amoxicilina*, *15 mg/kg*, *Agua de bebida*;
   - desde hoy, 3 días, carencia 3;
   - 200 aves;
   - diagnóstico "Enteritis en un sector del galpón".

   **Debe verse:**
   - Aparece como **Indicado · por iniciar**, con la carencia en *"Corre al iniciar"*.
   - Al productor y al operario les llega el aviso *"El veterinario indicó Amoxicilina…"*.
4. **Tratamientos:** la Enrofloxacina del día 24 con su diagnóstico.
   - Es un tratamiento que registró el personal y que el veterinario validó después. Ese camino sigue disponible.
5. **Alimentación:**
   - El plan del lote: Preinicio 0–10, Inicio 11–23, Crecimiento 24–35, **Acabado 36–40 (actual)** y Retiro 41–70.
   - Las **dos variaciones** que hizo el veterinario, con su motivo:
     - Inicio prolongado por el peso bajo del día 16;
     - alimento de retiro por el tratamiento.
   - Pulsar **Variar plan**, cambiar por ejemplo el producto de Retiro, escribir el motivo y guardar → aparece en el historial.
6. **Revisión de bajas:**
   - **Por revisar** muestra el día 39 (y el de hoy si el operario ya registró), con las fotos de las bajas que subió el personal. En **Revisados** está el historial: el día 24 como **Posible brote** (enfermedad respiratoria, con la necropsia) y los demás como **Mortalidad normal**, con la causa según la edad.
   - Pulsar **Evaluar** en el día pendiente y probar los tres dictámenes:
     - **Mortalidad normal** + causa *Síndrome ascítico (mal de altura)* → pasa a **Revisados**.
     - **Requiere visita** + causa + fecha de mañana → al productor le llega la alerta **Visita** con la fecha.
     - **Posible brote** + causa + indicaciones (por ejemplo, "Aislar el galpón y retirar las aves muertas dos veces al día") → se avisa con alerta de **Salud** al productor y al personal, y se abre **Indicar tratamiento** con el diagnóstico ya escrito.
   - Opcional: adjuntar fotos de la necropsia en **Tus evidencias**.
   - **Debe verse:** la alerta de mortalidad de ese día se cierra sola con el dictamen, y en el **Panel** la columna *Revisión del veterinario* muestra el resultado.
7. **Alertas:** las de *Salud* del día 24 aparecen atendidas por él. Las de *Ambiente* y *Crecimiento* las ve como "Ver", porque las atiende el productor.
8. **Parámetros de alerta:** el umbral de mortalidad diaria está en **0,4 %** de las aves vivas (en el lote de la demostración, unas 20 aves). Es un porcentaje para que sirva igual en lotes grandes y chicos; la ayuda muestra cuántas aves son en un lote de 5 000 y de 1 000. Solo el veterinario puede cambiarlo (de 0,05 % a 5 %).

---

## 4. Operario: la receta y el registro de hoy

Cuenta: `operario@avismart.local`

1. **Vacunas y tratamientos:**
   - El aviso azul *"El veterinario indicó Amoxicilina (15 mg/kg)…"*.
   - En la tabla, pulsar **Iniciar** → fecha de hoy → **Iniciar tratamiento**.
   - **Debe verse:** pasa a **Conforme**, su carencia empieza a correr y el aviso de Alertas se cierra solo.
   - *Vacunas*:
     - 5 **Conformes**: Marek y Newcastle + Bronquitis vinieron de la incubadora; Gumboro, Bronquitis H120 y Newcastle La Sota se aplicaron en el galpón.
     - La que programó el veterinario, lista para **Registrar aplicación**.
2. **Registro del día** (hoy es el día 40):
   - El campo **Tipo de alimento** ya viene con **Acabado**, el que indica el plan. Solo se cambia si se dio otro.
   - Guardar:

   | Aves muertas | Alimento (kg) | Agua (L) | Peso por ave (g) |
   |---|---|---|---|
   | 2 | 1035 | 1900 | 2960 |

   - **Evidencias (opcionales):** en cada sección se puede adjuntar una foto o PDF: *Fotos de las bajas*, *Alimento y agua* (sacos, balanza, medidor) y *Pesaje de la muestra*.

   **Debe verse:** se guarda sin alertas y el Panel se actualiza. En **Lotes → Evidencias** del Galpón 01, la sección **5. Registros del día** muestra los archivos con la fecha del día al que pertenecen.
3. **Alimentación:** el plan del lote en modo consulta. Solo el veterinario lo puede variar.
4. **Cámara:** el Galpón 01 sin señal (cámara simulada) y la última lectura de clima.
5. **Debe verse:** el operario no tiene Lotes, Granjas ni Personal, y no puede atender alertas.

---

## 5. Productor: cerrar la campaña

Cuenta: `productor@avismart.local`. Con el lote en el día 40 y la saca prevista el día 42, se puede mostrar el cierre.

> **Ojo con la carencia:** si en las secciones 3 y 4 se indicó e inició la Amoxicilina, el cierre de hoy se **bloquea** con *"La fecha de faena (…) cae dentro de la carencia de Amoxicilina…"*. Es la regla funcionando y sirve para mostrarla. Para hacer además el cierre completo, vuelve a correr `python -m app.demo_docente` antes de esta sección, o muestra el cierre antes de la receta.


1. **Lotes → Cerrar lote** en el **Galpón 01**.
   - La fecha de faena viene con la de hoy.
   - Aves vendidas y costo de pollitos se llenan solos: 5.000 × S/ 2,30 = **S/ 11.500**.
   - Completar:

   | Campo | Valor |
   |---|---|
   | Peso total vendido | 13860 kg (≈ 2.900 g por ave) |
   | Precio por kg | S/ 6.20 |
   | Alimento / sanidad / otros | 46365 / 1050 / 4500 |

   **Debe verse:** ingreso **S/ 85.932** y costos **S/ 63.415**, con un margen cercano a **S/ 22.517**. El alimento sale de 21.565 kg × S/ 2,15. Pulsar **Confirmar cierre**.
2. Pestaña **Cerrados**: ahora están las dos campañas; en cada una, **Descargar** ofrece su reporte de cierre en PDF y Excel.
3. **Abrir un lote nuevo en vivo** en el **Galpón 03**:
   - Línea **Hubbard**: la ayuda de "Peso objetivo" sugiere el peso de la curva para la edad de saca, con el botón **Usar este peso**.
   - Incubadora: elegir de la lista (por ejemplo, **Avinka**) o escribir otra.
   - **Vacunas de la incubadora:** marcar *Marek (HVT)*. Al abrir el lote aparece en Sanidad como **Aplicada · por revisar**.
   - Recibidos 5.000, descartados 30, peso al llegar 42 g, precio S/ 2.30.
   - **Evidencias:** adjuntar una foto o PDF de la **guía de remisión** (obligatoria; sin ella no se abre el lote) y, si se quiere, fotos del galpón preparado, el certificado de vacunación y fotos de la recepción.
4. En la lista de lotes, pulsar **Evidencias** en el lote del Galpón 01: aparecen la guía de remisión y el certificado de vacunación (PDF) de la demostración.

> Si no se quiere cerrar el lote durante la presentación, basta con mostrar el formulario y pulsar **Cancelar**.

---

## 6. Administradores: productor y plataforma

El rol heredado **ADMIN** se retiró (01/12/2026). Hay dos administradores, cada uno en su ámbito:

- **Productor:** administra su cliente (granjas, lotes, personal y reportes).
- **Plataforma:** administra AviSmart (solicitudes, clientes y cuentas de plataforma).
- **Debe verse:** la cuenta antigua `admin@avismart.local` ya no entra (queda desactivada, con su historial). Si se intenta entrar, el sistema la rechaza como una cuenta inactiva.

---

## 7. Formulario de contacto protegido

Detalle completo en `SEGURIDAD_CONTACTO.md`. Prueba rápida en `http://127.0.0.1:5173/contacto`:

1. Correo `ademir@gmial.con` → **"El dominio del correo no existe o no recibe mensajes"**.
2. Correo `bot@mailinator.com` → **"No se aceptan correos temporales o desechables"**.
3. Celular `12345` → **"El celular debe tener 9 dígitos y empezar con 9…"**. Dejarlo vacío también es válido.
4. Correo válido de Gmail → **"Revisa tu correo"**. Mientras no se confirme, la solicitud **no aparece** en Plataforma → Solicitudes.
5. Pulsar **"Confirmar mi correo"** → **"¡Correo confirmado!"** y la solicitud aparece en *Nuevas*.
6. Abrir el mismo enlace otra vez → **"El enlace no es válido o ya fue usado"**.

---

## 8. Claves y recuperación de acceso

Usar una cuenta de prueba (por ejemplo, un operario creado por el productor) para no cambiar la clave de las cuentas de demostración.

1. **Primer ingreso con clave temporal:** entrar con la clave temporal → lleva a **Cambiar clave**.
2. **Espacios:** poner una clave nueva que termine en espacio → **"La clave no puede empezar ni terminar con espacios"**.
3. **Ver la clave y Bloq Mayús:** el ojo 👁 muestra la clave; con Bloq Mayús activado aparece el aviso **"Bloq Mayús está activado"**.
4. **Cambiar clave cierra otras sesiones:** con la cuenta abierta en dos navegadores, cambiar la clave en uno → el otro vuelve al login al recargar.
5. **¿Olvidaste tu clave?:** en el login pulsar **"¿Olvidaste tu clave?"** y escribir el correo → **"Si el correo está registrado, te enviamos un enlace…"**. Con un correo que no existe aparece **el mismo mensaje**.
6. Pulsar **"¿Prefieres hacerlo ahora? Crear mi clave nueva"** y crear la clave → **"Clave actualizada"**. Entrar con la clave nueva funciona; con la anterior, no.
7. Abrir el mismo enlace otra vez → **"El enlace no es válido o ya fue usado"**.
8. **Emergencia (sin correo):** desde el servidor:

   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m app.restablecer_clave --email correo@dominio.com
   ```

   Muestra una clave temporal nueva para esa cuenta.

---

## 9. Validaciones de datos

Se pueden probar sin guardar nada, porque todos estos datos se rechazan:

| Dónde | Dato | Debe verse |
|---|---|---|
| Registro del día | Peso por ave 500 g en el lote del día 40 | *"Un peso promedio de 500 g no es posible para un pollo de 40 días…"* |
| Registro del día | Alimento muy por encima de lo posible | El navegador no deja enviarlo; el servidor responde *"…son más de 350 g por ave al día"* |
| Clima | 500 °C | *"«temperatura (°C)» debe ser menor o igual a 50."* |
| Tratamiento | Fecha de inicio futura | *"…la fecha de inicio no puede ser futura"* |
| Vacuna | Fecha fuera de la campaña | *"La fecha programada debe caer dentro de la campaña…"* |
| Cerrar lote | Lote sin registros diarios | *"El lote no tiene registros diarios…"* |
| Cerrar lote | Fecha de faena anterior al último registro | *"Hay registros diarios hasta el …: la fecha de faena no puede ser anterior"* |
| Cerrar lote | Peso total que da un promedio absurdo | *"…el peso promedio sería … g por ave. Revisa…"* |
| Nueva cuenta | Correo con ñ o tildes | *"El correo no es válido. Revisa que no tenga espacios, tildes ni ñ"* |

---

## 10. Login, reportes y Telegram

1. **Bloqueo del login** (usar un correo que no exista, para no bloquear una cuenta real):
   - con 4 claves erróneas → *"Te queda 1 intento antes de un bloqueo temporal"*;
   - al 6.º intento → *"Demasiados intentos fallidos. Espera 15 minutos o usa «¿Olvidaste tu clave?»"*.
2. **Recepción en los reportes:** en un lote cerrado, el PDF tiene la sección **"Recepción de pollitos"** y el Excel una hoja **"Recepción"**. Incluyen proveedor, guía, sexo, recibidos, descartados, alojados, peso al llegar, precio y costo de pollitos, y meta.
3. **Aviso de solicitud nueva:** al confirmar una solicitud de contacto llega un aviso al canal de Telegram de la plataforma y un correo a las cuentas de plataforma, si están conectados.
4. **Telegram por cliente:** como productor, *Personal y ajustes → Notificaciones → Vincular Telegram*. Si no está activo, la pantalla dice *"Las alertas por Telegram aún no están activas para tu cuenta. Escríbenos desde Soporte y las activamos."*

---

## 11. Plataforma: solicitudes, soporte y baja de clientes

Cuenta de plataforma.

### 11.1 Pestañas de Solicitudes

| Pestaña | Qué muestra | Botones al abrir |
|---|---|---|
| Nuevas | Sin atender | Descartar · Marcar contactada · Convertir en cliente |
| Contactadas | Ya se habló con la persona | Descartar · Convertir en cliente |
| Clientes | Clientes **vigentes** | — |
| Descartadas | Descartadas y **clientes dados de baja** | Volver a Nuevas (solo las descartadas) |
| Todas | Historial completo, sin las sospechosas | — |
| Sospechosas | Separadas por el antispam | Es legítima · Descartar |

**Debe verse:** una solicitud descartada **no** tiene "Convertir en cliente".

### 11.2 Un correo, una cuenta

1. Enviar desde Contacto una solicitud con el **correo del productor de un cliente existente** (por ejemplo, `productor@avismart.local` no sirve porque `.local` no recibe correos; usar el Gmail de un cliente creado en la sección 1).
2. **Debe verse:**
   - En la lista, debajo del nombre: *"· ya es cliente: …"*.
   - Al abrirla, el aviso *"Este correo ya tiene una cuenta en el cliente …"*. Si está suspendido, el aviso indica cómo reactivarlo.
   - En lugar de **Convertir en cliente** aparece **Ver cliente**.
3. Si aun así se intenta crear el cliente, el sistema lo rechaza: *"Ese correo ya tiene una cuenta en el cliente «…»…"*.

### 11.3 Modo soporte

1. Ficha de un cliente → **Entrar como soporte**.
2. **Debe verse:**
   - El sistema del cliente con permisos de productor.
   - La franja amarilla *"Modo soporte en … Trabajas con los permisos de su productor y lo que hagas queda registrado a tu nombre"*.
   - Abajo a la izquierda, **"Soporte AviSmart"**.
3. Registrar una granja y un galpón, y abrir el primer lote: quedan en ese cliente.
4. **Salir del modo soporte** → vuelve a la ficha del cliente con la sesión de plataforma.
5. **Debe verse:** el modo soporte no da acceso a las pantallas de plataforma ni permite cambiar la clave, y dura como máximo 4 horas.

### 11.4 Eliminar un cliente

1. Ficha del cliente de prueba → **Suspender**. Aparece el botón **Eliminar**.
2. **Eliminar** → el panel pide **escribir el nombre del cliente**. Con un nombre distinto no se borra nada.
3. Escribir el nombre y pulsar **Eliminar para siempre**.
4. **Debe verse:**
   - Se descarga un archivo `cliente_<nombre>_<fecha>.json` con toda su información, sin claves.
   - Se vuelve a la lista con el aviso *"… fue eliminado. Se descargó el archivo con su información."*
   - Su solicitud pasa a *Descartadas* como **"Cliente dado de baja"**.
   - Su correo queda libre para volver a usarse.
5. En el servidor quedan la copia de respaldo `backend/respaldos/avismart_antes_eliminar_<nombre>_<fecha>.db` (con PostgreSQL, `.sql`) y la exportación en `backend/respaldos/clientes/`.

---

## 12. Sensor IoT del galpón (M7)

Cuenta: `productor@avismart.local`

1. **Granjas y galpones:** la columna **Sensor** muestra *Sin sensor*, *En línea · hace 1 min* o *Sin señal*. En el Galpón 01 pulsar **Sensor → Activar sensor** (o **Generar nueva clave** si ya estaba activo).
   - **Debe verse:** la **dirección** y la **clave** del equipo (`avs_…`), con el aviso de que se muestran solo esta vez. Pulsar **Copiar**.
2. **Encender el simulador** (hace lo mismo que el ESP32 del galpón), en una terminal dentro de `backend`:

   ```
   .venv\Scripts\python -m app.simulador_iot --clave avs_LA_CLAVE_COPIADA
   ```

   Envía una lectura por minuto, con el ciclo del día (más fría de madrugada) y una falla de vez en cuando. Para forzar la alerta: `--base 30` (galpón sobrecalentado). Se detiene con **Ctrl+C**.
3. **Debe verse:**
   - En la terminal, cada lectura con `ok` o `ALERTA: Temperatura … fuera del rango …`.
   - En **Granjas y galpones** y en **Cámara**: el sensor **En línea**.
   - En el **Panel**: la última lectura dice *"sensor del galpón"*, y las lecturas fuera de rango aparecen en **Alertas** como *Ambiente*.
4. **Seguridad:** una clave inventada se rechaza (*"Clave de sensor no válida"*); dos envíos en menos de un minuto también (*"Envía como máximo una lectura por minuto"*); al **Desactivar** el sensor, el equipo deja de poder enviar.
5. Si el simulador se apaga, a los 10 minutos el sensor pasa a **Sin señal**.
6. **Aire, agua y cámara:** agregar `--aire --foto ruta\a\foto.jpg` al simulador.
   - **Debe verse:** en el Panel, la línea *Aire: CO₂ … · amoníaco …*; en Registro del día, *"El medidor del galpón lleva … L hoy"*; en **Cámara**, la última foto en lugar de OFFLINE (si pasan 30 minutos sin fotos, vuelve a OFFLINE).
   - Con CO₂ sobre 3000 ppm o amoníaco sobre 25 ppm aparece la alerta de **Ambiente**.

El programa para el ESP32 y la ESP32-CAM, las conexiones y el contrato de datos están en `hardware/README.md`.

---

## 13. Datos para la predicción y la IA

1. **Panel** (productor): la tarjeta **Predicción a la saca** muestra el peso estimado, su rango, la diferencia con la meta, la mortalidad final y la uniformidad. Necesita al menos 3 registros; cuando el lote pasa la edad de saca, avisa que ya no aplica.
2. **Registro del día:**
   - *De ellas, sacrificadas*: más que las bajas del día → *"Las aves sacrificadas no pueden ser más que las bajas del día"*.
   - *Horas de luz*: opcional.
   - *Pesos de cada ave*: con 5 o más pesos, el promedio se calcula solo y se muestra la uniformidad.
3. **Vacunas y tratamientos → Oximetría** (veterinario): la lista semanal de SpO₂. Pulsar **Nueva medición** con 5 puntos o más por debajo de la anterior → al productor le llega la alerta de **Salud** *"Oxígeno en sangre en descenso…"*.
4. **Cerrar lote:** la sección **Datos del camal** (opcional) pide peso de canal, aves decomisadas y lesiones en patas. Con esos datos, el PDF muestra el rendimiento de canal.
5. **Altitud:** el Panel muestra la altitud de la granja, calculada con sus coordenadas.

---

## 14. Pesaje del lote

1. **Panel:** la tarjeta **Pesaje del lote** muestra:
   - La **ganancia diaria** de los últimos 7 días frente a la curva de la línea. En la demostración sale cerca del 98 %.
   - El **CV**, la uniformidad, el rango de pesos y la desviación.
   - El **histograma** de la última muestra de 50 aves. Las barras verdes son las aves dentro de ±10 % del promedio.
2. **Registro del día → 4. Pesaje:** tiene cuatro modos. El sistema sugiere **En grupo** hasta el día 21 y **Ave por ave** desde el 21.
   - *En grupo*: anotar `10` aves y `9.5` kg → el promedio queda en 950 g. Con **Otra pesada** se agregan más grupos.
   - *Ave por ave*: con 5 o más pesos se calcula el promedio y la uniformidad.
   - *Machos y hembras*: cada sexo necesita 5 pesos o más. El Panel muestra el promedio y el CV de cada uno.
3. **Alertas de crecimiento:**
   - Con una muestra de CV mayor a 10 % → *"Lote disparejo…"*. En la última semana antes de la saca, el mensaje advierte de los problemas en el camal.
   - Si la ganancia de los últimos días cae por debajo del 90 % de la curva, a partir del día 7 → *"Ganancia diaria de … g en los últimos … días…"*.
4. **Balanza automática (simulada):**
   1. Activa el sensor del Galpón 01 en **Granjas y galpones → Sensor** y copia la clave.
   2. Desde `backend`: `.venv\Scripts\python -m app.simulador_iot --clave avs_... --balanza 2900 --pesadas 80 --solo-balanza --veces 1`. La consola muestra, por ejemplo, *"balanza: 80 pesos, 68 válidos"*.
   3. **Panel → Pesaje del lote:** aparece *Balanza automática · En línea*, con las pesadas del día, las válidas y las descartadas (ave subiendo o bajando, dos aves juntas), más el promedio y el CV.
   4. **Registro del día → Pesaje:** se elige solo el modo **Balanza automática**. El peso promedio se llena con las pesadas válidas y no se puede editar. Al guardar, el Panel indica *"balanza automática"* como origen de la muestra.
   5. Si se cambia la fecha a un día sin pesadas → aviso *"La balanza tiene 0 pesada(s) válida(s)…"*.

---

## 15. Inventario de alimento

1. **Alimentación → Inventario de alimento** (productor u operario): en la demostración muestra unos 5400 kg, que alcanzan para unos 5 días. Debajo se ve la tabla por tipo de alimento y las 14 entregas del lote con su guía.
2. **Registrar entrega:** se ingresan la fecha, el tipo, los kilos, el costo (opcional), el proveedor y la guía. Los kilos que quedan se recalculan al guardar.
   - Tipo de alimento que no está en el plan, o fecha futura → mensaje de error.
   - El veterinario ve el inventario, pero no registra entregas.
3. **Alerta para pedir a tiempo:** si el alimento alcanza para menos de 3 días, al guardar el registro del día llega la alerta **Alimento**: *"Alimento para N días: quedan … kg…"*. Para probarla, quita entregas de Acabado hasta que queden menos de 3000 kg y guarda un registro. La tarjeta **Atención** del Panel también lo muestra.
4. **Quitar** una entrega: solo el productor, y mientras el lote esté activo.
5. **Cerrar lote:** el costo de alimento se propone solo, con la suma del costo de las entregas.

---

## 16. Comparativo de campañas

1. **Lotes › Comparativo** (productor): la demostración trae 5 campañas: la actual (en curso), la anterior y tres más antiguas.
   - Cobb 500 de enero: buena campaña.
   - Ross 308 de marzo: brote en la semana 2.
   - Hubbard de mayo: heladas.
2. **Gráfico:** las pestañas cambian el indicador: margen por ave, EPEF, conversión, mortalidad, peso de venta y costo por kg.
   - Bajo el título dice si conviene un valor mayor o menor.
   - La mejor campaña cerrada lleva la marca *mejor*.
   - La campaña en curso aparece con barra rayada en los indicadores productivos. No aparece en los económicos, porque aún no tiene cierre.
   - Al pasar el mouse sobre una barra se ve el detalle.
3. **Todas las campañas:** la tabla completa con mortalidad, FCR, EPEF, peso, uniformidad, costo por kg, margen y rendimiento de canal. FCR y EPEF coinciden con el panel y el reporte de cada lote.
4. **Promedios por galpón o por línea:** solo cuentan las campañas cerradas. En la demostración, el Galpón 03 queda último por el brote.

---

## 17. Bandeja del veterinario

1. Entra como **veterinario**: ahora la primera pantalla es **Mi bandeja**. Muestra cada lote activo con sus pendientes, y primero los que tienen bajas sobre el umbral:
   - Días con bajas **sobre el umbral** sin dictamen. Los días normales no cuentan: en **Revisión de bajas** el aviso *"N día(s) con bajas bajo el umbral"* trae el botón **Dar por normales**, que los deja revisados de una vez con la causa *"Mortalidad esperable para la edad"*.
   - Alertas de salud abiertas.
   - Tratamientos por validar.
   - Fechas de vacuna por aprobar.
   - Vacunas por dar conformidad.
   - Oximetría atrasada (más de 7 días sin medición).
2. Tocar un pendiente abre ese lote en la pantalla y la pestaña que corresponde. Por ejemplo, *vacunas por dar conformidad* abre Vacunas y tratamientos en la pestaña Vacunas.
3. **Visitas programadas:** aparecen arriba, con un botón **Registrar informe**. Si la fecha ya pasó sin informe, figura en rojo como *sin informe*.

---

## 18. Visitas técnicas

1. **Sanidad › Visitas técnicas.** En la demostración hay tres visitas:
   - **Día 25 (por las bajas):** lote enfermo, aerosaculitis en la necropsia. El productor ya la leyó.
   - **Día 35 (rutina):** lote sano, pododermatitis de 35 puntos (bueno). Sin leer.
   - **Mañana:** programada.
2. **Veterinario → Registrar informe** en la visita programada, o **Registrar visita** si no estaba programada. El formulario tiene cinco partes:
   1. Fecha, estado del lote y aves en la muestra.
   2. Puntuaciones: cuántas aves recibió cada puntaje en pododermatitis, marcha, tarso y plumaje. El índice se calcula mientras se escribe.
   3. Necropsia por sistemas: cuántas aves tenían cada lesión.
   4. Condiciones del galpón: bien, regular o mal.
   5. Hallazgos y recomendaciones (obligatorias).
3. Errores esperados:
   - Más aves puntuadas que la muestra → *"…hay más aves que en la muestra"*.
   - Más aves con una lesión que las necropsiadas → *"entre 1 y N aves"*.
4. Al guardar, el productor recibe la alerta **Visita** *"Informe de la visita del …"* con las recomendaciones.
5. **Productor → Ver informe:** **Descargar PDF** y **Confirmar lectura**. Al confirmar, la alerta queda atendida y el veterinario ve *Leída*.
6. **Programar visita** (veterinario): queda en su bandeja. El dictamen *Requiere visita* de la revisión de bajas también la programa sola.

---

## 19. Uso de antibióticos e informe sanitario

1. **Vacunas y tratamientos:** arriba aparece **Uso de antibióticos**. En la demostración dice:
   - **TI100 = 12,22 %**: enrofloxacina a todo el lote durante 5 de 40 días.
   - **1** tratamiento con antibiótico.
   - **1 de uso restringido** (AMEG B). La enrofloxacina es una fluoroquinolona.
   - Los anticoccidiales (amprolio, toltrazuril) y las vitaminas no cuentan.
2. Si se registra otro antibiótico, por ejemplo amoxicilina a 500 aves por 5 días, el TI100 sube. La amoxicilina es AMEG D (*prudencia*).
3. **Informe sanitario (PDF)**, en la misma pantalla o en **Lotes → Descargar → Informe sanitario**. Incluye:
   - El resumen del lote y la conclusión sobre las carencias, al inicio.
   - Las vacunas.
   - Los tratamientos con su fecha libre para faena.
   - El uso de antibióticos con su fórmula.
   - Las causas de muerte según los dictámenes del veterinario.
   - Las visitas técnicas.
4. **Comparativo → Antibióticos:** el TI100 de cada campaña. Menos es mejor.

---

## 20. Protocolos del veterinario

1. **Sanidad › Protocolos.** La demostración trae cinco recetas modelo: colibacilosis, enfermedad respiratoria, enteritis necrótica, coccidiosis y estrés por calor. También trae el plan de vacunación del cliente: Gumboro y bronquitis el día 14, Newcastle La Sota el 18 y Gumboro plus el 21.
2. **Nuevo protocolo** (veterinario): diagnóstico, medicamento, dosis, vía, días, carencia e indicaciones.
   - Carencia menor que la etiqueta → *"La carencia de … es de al menos N días según su etiqueta"*.
   - El productor ve los protocolos, pero no los edita.
3. **Vacunas y tratamientos → Indicar tratamiento → Usar un protocolo:** se llenan medicamento, dosis, vía, días, carencia y diagnóstico. Solo falta ajustar la fecha y las aves.
4. **Plan de vacunación:** se edita el día y la nota, se agregan o quitan vacunas, y se pulsa **Guardar plan**. Si está vacío, **Partir del calendario base** lo llena con el catálogo.
5. **Al abrir un lote** el plan se programa solo: el aviso dice *"Se programaron N vacunas del plan del veterinario"* y las vacunas aparecen *Por aplicar*. **Vacunas y tratamientos → Aplicar plan de vacunas** (veterinario) sigue sirviendo para un lote abierto antes de definir el plan: programa las vacunas del plan que falten.
   - No repite las que ya están.
   - No programa fechas pasadas, y explica cuáles omitió.
   - En el lote de la demostración no crea ninguna, porque ya tiene todas. Para verlo funcionar, abre un lote nuevo en el Galpón 03.

---

## 21. Laboratorio

1. **Sanidad › Laboratorio.**
   - **Respuesta a las vacunas** compara el GMT de los días 1 y 28.
     - Newcastle: de 4414 a 6468, con CV de 11 % (parejo).
     - Gumboro: de 5133 a 3446, con CV de 31 % (aceptable).
   - Debajo está la lista de muestras:
     - El cultivo del brote, con *E. coli* positiva y su antibiograma.
     - El agua, negativa.
     - Una serología de bronquitis que espera resultado.
2. **Registrar envío** (veterinario): tipo, prueba, fecha de toma, aves o muestras, laboratorio y motivo.
3. **Registrar resultado:**
   - **Serología:** se pegan los títulos de cada ave y se calculan el GMT, el CV y el % de aves seropositivas.
     - Más títulos que aves sangradas → *"Hay más títulos que aves sangradas"*.
   - **Otras pruebas:** positivo, negativo o no concluyente, con su detalle, como el agente o el antibiograma.
   - **Positivo** → al productor le llega la alerta de salud *"Laboratorio: … POSITIVO…"* con la indicación del veterinario.
4. Una muestra sin resultado después de 7 días aparece en **Mi bandeja**.
5. El **informe sanitario (PDF)** incluye la sección **Laboratorio**.

---

## 22. Bioseguridad y vacío sanitario

1. **Granja › Bioseguridad** (productor; el operario y el veterinario: **Bioseguridad**).
   - **Vacío sanitario:** Galpón 01 *Con lote*; Galpón 02 y 03 *Listo* (limpieza completa y más de 14 días de vacío).
   - **Inspecciones:** 77 % hace dos meses y 88 % hace 10 días, con lo que falta corregir.
2. **Nueva inspección** (veterinario o productor): 17 puntos en 6 grupos, cada uno *Sí*, *No* o *No aplica*.
   - El puntaje cuenta solo los que aplican.
   - Si falta responder uno → *"Responde todos los puntos…"*.
3. **Vacío sanitario** (productor u operario):
   1. Al cerrar un lote, su galpón pasa a *Sin limpieza*.
   2. **Registrar limpieza:** se marcan los pasos con su fecha (retiro de cama, lavado, desinfección, cama nueva, etc.) y el desinfectante. Se puede completar en varias veces.
   3. Con los 4 pasos obligatorios y 14 días de vacío, el galpón queda *Listo*.
4. **Abrir lote** en un galpón *Sin limpieza*, *Limpieza incompleta* o *En vacío* → aviso amarillo *"Vacío sanitario: …"*. No impide abrir el lote: la decisión es del productor.
5. **Mi bandeja** muestra la inspección atrasada si pasan más de 30 días sin una.

---

## 23. Libro de medicamentos

1. **Sanidad › Libro de medicamentos.** Aviso rojo: *1 lote vencido* (vitaminas VT-0921) y *1 por vencer* (doxiciclina DX-1187, en 20 días). El almacén está ordenado por vencimiento.
2. **Registrar ingreso:** medicamento del catálogo, lote del fabricante, vencimiento, cantidad, unidad, registro SENASA, fecha, guía o factura y proveedor.
   - Vencimiento igual o anterior al ingreso → *"El producto ya llegó vencido…"*.
3. **Registrar uso:** fecha, cantidad y el **tratamiento** del lote en el que se usó. Si no es un tratamiento, se escribe el motivo, por ejemplo descarte o devolución.
   - Más de lo que queda → *"Solo quedan N…"*.
   - Un tratamiento de otro medicamento → *"Ese tratamiento es de …"*.
   - Un lote vencido solo se puede **Descartar**: usarlo después de su vencimiento → *"El lote … venció el …"*.
4. Tocar una fila muestra sus movimientos. Por ejemplo, EN2409B: 1,2 L al tratamiento del Galpón 01 del 02/11.
5. **Informe sanitario (PDF)** → la tabla de tratamientos muestra el **lote del fármaco** usado: trazabilidad.
6. **Mi bandeja** (veterinario) avisa de los lotes vencidos o por vencer del almacén.
7. **Quitar** un ingreso: solo el productor, y solo si no tiene movimientos.

---

## 24. Alertas por correo

1. **Personal y ajustes → Notificaciones** (cualquier rol). Arriba está **Alertas por correo** y, para el productor, debajo sigue Telegram.
2. Cada persona elige si recibe alertas en su correo y de qué tipos. Si no eligió nada, vale lo de su rol:
   - Productor: todas.
   - Veterinario: salud, vacunas y visitas.
   - Operario: ninguna.
3. Quitar *Ambiente del galpón* y pulsar **Guardar preferencias** → *"Listo. Estas alertas llegarán a tu correo."*. Sin ningún tipo marcado no se puede guardar.
4. Las alertas que nacen juntas (un registro del día puede dar mortalidad y ambiente a la vez) llegan en **un solo correo** por persona, con el botón **Ver alertas**. El envío va en segundo plano: el registro no espera al correo.
5. **Alertas → abrir una alerta:** la ficha muestra el estado del correo: *enviado*, *no se pudo enviar*, *nadie la pidió por correo* o *envío no activo*.
6. Las cuentas de **Demostración** (`@avismart.local`) no reciben correos, porque no son buzones reales. Para probar un envío real, se crea una cuenta con un correo propio en *Personal*.

---

## 25. Registro sin señal

Para probarlo en la computadora: F12 → pestaña **Network (Red)** → en *No throttling* elegir **Offline**.

1. Entrar como **operario** con señal y abrir **Registro del día**: el equipo guarda una copia del lote.
2. Poner **Offline**. Arriba aparece *"Sin conexión. Puedes seguir con el registro del día…"*. Si se va a otra pantalla y se vuelve, el formulario abre con la copia: *"Ves los datos del lote guardados en este equipo el … a las …"*.
3. Llenar el registro y **Guardar registro** → *"Registro del … guardado en este equipo"*. Arriba: *"1 registro espera señal"* con el botón **Enviar ahora**. Esa fecha queda bloqueada para no registrarla dos veces.
4. Volver a **No throttling**: el registro se envía solo (*"Se envió el registro que estaba guardado en el equipo"*) y el formulario muestra *"Volvió la señal: el registro … ya se envió"*. Las alertas aparecen como siempre. Si el evento de conexión no llega, se reintenta cada minuto.
5. Si el servidor lo rechaza (por ejemplo, otra persona ya registró ese día), queda en rojo con **Reintentar** o **Descartar**.
   - Las alertas que genere el registro atrasado dicen de qué día son (*"Mortalidad del 30/11/2026: …"*) y en **Alertas** aparecen con esa fecha. El dictamen del veterinario cierra la alerta de ese día aunque el registro haya llegado tarde, y la alerta de hoy se crea igual.
6. Al **cerrar sesión** con registros sin enviar, el sistema pregunta antes. Las copias del lote se borran al salir.
7. Sin señal no se puede usar *Balanza automática* (las pesadas están en el servidor) ni subir fotos; el resto del registro funciona.
8. En la versión publicada (`npm run build`), la aplicación misma también abre sin señal, porque queda guardada en el equipo.

---

## 26. Ajustes del flujo diario

1. **Pesaje diario obligatorio:** en **Registro del día** el peso es obligatorio todos los días; sin él, *"Falta el peso promedio de la muestra: el pesaje es diario…"*. Solo el día de llegada dice *"opcional el día de llegada"*. En el panel, *Últimos días* muestra la columna **FCR** (conversión ajustada acumulada a cada día) y el indicador de conversión agrega *"últimos 7 días"*. En Telegram, un mensaje corto sin peso hace que el bot lo pida, sin botón *No se pesó*.
2. **Vacuna ya aplicada** (productor u operario): **Programar vacuna** → marcar *"Ya se aplicó en el galpón (no estaba programada)"* → fecha en que se aplicó y nota → **Registrar aplicación**. Queda *Aplicada · por revisar* y el veterinario solo da su conformidad.
3. **Motivo del tratamiento:** al **Registrar tratamiento**, el personal puede escribir *¿Por qué se aplicó?*. Cuando el veterinario lo valida, su observación aparece aparte (*Observación del veterinario*) y el motivo no se pierde: es el que sale en *Uso de antibióticos* y en el informe sanitario.
4. **Fotos del registro:** las zonas de fotos del registro del día llevan el "?" de ayuda porque son opcionales; el "*" queda solo para la guía de remisión al abrir un lote, que sí es obligatoria.
5. **Lectura de clima atrasada:** **Panel → Clima del galpón → Lectura** tiene *Hora de la lectura*. Vacía = ahora; se puede anotar una de hasta 7 días atrás (por ejemplo, la de la madrugada). La alerta de temperatura queda con el día de la lectura. Una hora futura → *"…no puede ser futura"*.
6. **Una sola alerta de alimento:** mientras la alerta de alimento esté abierta, no se repite cada día: se actualizan sus números. Si el consumo anotado supera las entregas, el inventario muestra *"Sin entrega registrada: N kg"* en vez de "Quedan 0 kg".
7. **Sobrante de alimento:** al abrir un lote en un galpón cuyo lote anterior cerró hace menos de 60 días con alimento sobrante, **Alimentación → Inventario** muestra *"Del lote anterior de este galpón quedaron N kg…"* con **Pasar a este lote**. Entra como entrega sin costo (ya se pagó en la campaña anterior) y solo una vez.
8. **Nombres con abreviatura:** al crear una cuenta se acepta *"Dra. Ana Pérez"* o *"Ing. Luis Mamani"*.
9. **Comparativo del veterinario:** el veterinario tiene **Comparativo** en su menú, con mortalidad, conversión, EPEF, peso, uniformidad y antibióticos. No ve costos ni márgenes, que son del productor.

---

## 27. Exportar en cualquier momento

1. **Productor → Lotes → Activos → Descargar** en el Galpón 01. El panel muestra *Reporte al día (PDF)*, *Reporte al día (Excel)*, *Registros diarios (CSV)* e *Informe sanitario (PDF)*.
   - **Reporte al día (PDF):** dice *"Reporte del lote en curso"* y *"Datos al … día N de vida. El lote sigue en el galpón…"*. Trae los indicadores de hoy, el estándar, la mortalidad por edad, las bajas por causa, la recepción, el gráfico de peso, los registros y la sanidad. No trae *Resultado económico*.
   - **Reporte al día (Excel):** la primera hoja se llama **Avance** (aves vivas, último pesaje, alimento, FCR ajustado, común y de 7 días). No hay hoja *Cierre* ni margen.
   - **Registros diarios (CSV):** se abre en Excel con las tildes bien; la primera fila es *Fecha, Día de vida, Mortalidad, Sacrificadas, Alimento kg…*.
2. En un lote **cerrado**, **Descargar** ofrece el *Reporte de cierre*, igual que antes.
3. **Exportar todo** (arriba en **Lotes** o en **Comparativo**): baja `avismart-datos-AAAA-MM-DD.xlsx` con las hojas *Lotes*, *Registros diarios*, *Bajas por causa*, *Revisión de bajas*, *Sanidad* y *Laboratorio*. En *Lotes* están los dos lotes de la demostración, con su estado; el cerrado trae la venta, los costos y el margen.
4. **Veterinario → Panel del lote → Descargar:** solo ve *Registros diarios (CSV)* e *Informe sanitario (PDF)*. En **Comparativo → Exportar todo**, su Excel no trae las columnas de ingreso, costos ni margen.
5. El **operario** no tiene botón de descarga: por dirección directa la descarga responde *"Tu cuenta no tiene permiso para esta acción"*.

---

## 28. SENASA y SUNAT

**SENASA**
1. **Productor → Granjas y galpones → Editar** en la granja → *Registro SENASA (opcional)*: `0451-2024-SENASA` → **Guardar cambios**. Bajo el nombre de la granja aparece *Reg. SENASA 0451-2024-SENASA*. Un texto como `<script>` → *"El registro SENASA solo lleva letras, números…"*.
2. **Lotes → Descargar → Registro sanitario para SENASA (PDF)** en el Galpón 01. El PDF (apaisado) trae: establecimiento y lote, vacío sanitario previo, mortalidad/descarte/alimento/agua/ambiente por día, mortalidad por causa, vacunas, tratamientos con el registro SENASA del producto y el lote del fármaco, laboratorio, visitas, bioseguridad, avisos a SENASA y las líneas de firma. No trae costos ni ventas. El **Excel** trae una hoja por bloque.
3. El **veterinario** lo descarga desde **Panel → Descargar**. El operario no.
4. **Aviso:** **Veterinario → Laboratorio** → enviar una muestra *PCR · Newcastle* → registrar el resultado **Positivo**. La alerta dice *"Notificar a SENASA: Newcastle POSITIVO en … es de notificación obligatoria…"* y la atiende el veterinario anotando la fecha y el medio del aviso. En el registro sanitario aparece en *Avisos a SENASA*. Una serología *ELISA Newcastle* o un PCR de Gumboro positivo no generan este aviso.

**SUNAT**
5. **Productor → Compras y ventas (SUNAT)**. En *Datos de la empresa*, *RUC de la empresa* `20600000005` → **Guardar RUC**. Un RUC con el último dígito cambiado (`20600000004`) → *"El RUC no es válido…"*.
6. Elegir el **mes de llegada del lote**. En **Compras** está *Pollitos BB Cobb 500 · … × S/ …* con *Falta comprobante*; también los ingresos de alimento con costo y los gastos del lote.
7. **Anotar comprobante** → Factura, serie `F001`, número `4581`, RUC `20600000013`, *Incubadora San Fernando S.A.*, *Gravado (incluye IGV)* → **Guardar comprobante**. La fila muestra *Factura F001-4581* y el total separado en base + IGV (total ÷ 1,18). Arriba suben *Base imponible* e *IGV*.
8. Validaciones: factura sin RUC → *"Factura: falta el RUC del proveedor"*; recibo por honorarios → queda *Inafecto* aunque se elija gravado; el mismo comprobante del mismo proveedor en otra compra → *"…ya está anotado en otra operación"*; en una **venta** solo hay factura o boleta.
9. **Reporte del mes (Excel)** → `avismart-sunat-AAAA-MM.xlsx` con *Resumen*, *Compras*, *Ventas* y *Sin comprobante*.
10. Si se borra un gasto del lote o un ingreso de la bodega, su comprobante se borra con él.
11. El veterinario y el operario no tienen *Compras y ventas (SUNAT)* en su menú.

---

## 29. Prueba automática del flujo completo

`backend\tests\test_flujo_completo.py` recorre todo el uso del sistema con la API, en una base temporal (no toca la real ni envía correos):

```
cd backend
.\.venv\Scripts\python.exe -m unittest tests.test_flujo_completo -v
```

Pasos que recorre, en orden. Si uno falla, el error dice *"Falló el paso «…»"* y la prueba se detiene ahí:

1. Un cliente nuevo escribe desde Contacto. Mientras no confirme su correo, la plataforma no ve la solicitud.
2. Le llega el correo con el enlace, lo confirma (el enlace sirve una sola vez) y a la plataforma le llega el aviso *Nueva solicitud*. La solicitud pasa a *Contactada*.
3. La plataforma da de alta al cliente desde la solicitud. Al productor le llega el correo con su clave temporal y la solicitud queda como *Cliente*.
4. Primer ingreso del productor: con la clave temporal no puede trabajar hasta cambiarla.
5. Granja con registro SENASA y Galpón 01, con su almacén de sacos.
6. El productor crea al veterinario y al operario. A cada uno le llega su clave y la cambia al entrar.
7. El veterinario deja la receta modelo y el plan de vacunas.
8. Llega el alimento de inicio y se abre el lote Cobb 500 de 3000 pollitos, con la guía de remisión y las vacunas de la incubadora.
9. La campaña, 42 días de registros del operario:
   - Alimento por fase y gastos.
   - Vacunas del día 14 y 18: programar, aplicar y dar conformidad.
   - Visita e inspección de bioseguridad el día 21.
   - Día 25: 35 bajas. Llega la alerta, el operario envía las bajas, el veterinario da el dictamen *posible brote* con laboratorio, y el cultivo positivo confirma la causa.
   - Día 26: tratamiento con enrofloxacina, que el veterinario valida.
   - Día 28: PCR de Newcastle negativo, sin aviso a SENASA.
   - Día 35: el intento de saca se rechaza por la carencia.
   - Lecturas de clima de la última semana.
10. Antes de la saca: ninguna baja, vacuna ni tratamiento queda pendiente y la carencia ya terminó.
11. Cierre el día 42, con su ingreso y su margen. Después del cierre no se admiten más registros.
12. Descargas:
    - Reporte del lote en PDF y Excel.
    - Registros diarios en CSV.
    - Exportación de toda la empresa.
    - Registro sanitario para SENASA, sin datos económicos.
13. SUNAT: RUC de la empresa, factura de la venta y de los pollitos, y reporte del mes.
14. La campaña aparece en el comparativo y se registra la limpieza del galpón vacío.

---

## 30. Hoy, calendario y menú corto

Con la demostración del día (Galpón 01 en el día 40, saca el día 42):

1. **Productor:** entra directo a **Hoy**. Arriba: *Granja avícola Santa Rosa · Galpón 01 · Cobb 500*, *Hoy · día 40* y *Saca en 2 días*. Debajo están los cuatro indicadores: aves vivas, mortalidad, último peso y conversión ajustada.
2. **Para hoy**, de lo urgente a lo informativo. Cada tarea tiene un botón que lleva a su pantalla:
   - *Falta el registro de hoy* → **Ver registro**.
   - La alerta de temperatura de 26,4 °C → **Atender**.
   - *Saca en 2 días… la carencia terminó el 02/12* → **Preparar cierre**.
   - *Mañana empieza el alimento Retiro* → **Ver bodega**.
   - *Mañana viene el veterinario* → **Ver visitas**.
   - *1 informe de visita sin leer* → **Leer**.
   - *1 compra o venta del mes sin comprobante* → **Anotar** (SUNAT).
   - *Bodega: 106,7 sacos* (unos 5 días) → **Ver bodega**.
3. **Próximos días** (los 7 siguientes): visita y Retiro mañana, saca el miércoles 9, resultado esperado de la ELISA de bronquitis el sábado 12. **Ver calendario**.
4. **Calendario:** vista **Mes** (empieza en lunes). Colores por tipo: Producción en verde, Sanidad en azul, Alimento en amarillo y Bioseguridad en gris. Al hacer clic en un día se ve el detalle a la derecha, con **Abrir**, que lleva a su pantalla. Los filtros de arriba ocultan un tipo y, si hay varios galpones, se puede elegir uno. La vista **Agenda** muestra la lista por día; en el celular se abre así.
   - Diciembre trae: fin de carencia de la enrofloxacina (2), muestra ELISA (5), visita y Retiro (8), **saca prevista** (9), resultado esperado (12), *Galpón 01 listo para otro lote* (23 = saca + 14 días de vacío), vencimiento de la doxiciclina y la próxima inspección de bioseguridad (27).
   - Nadie carga estos eventos: salen del plan de vacunas, los tratamientos, las visitas, el laboratorio, el plan de alimento, la edad de saca, el vacío sanitario, las inspecciones y el libro de medicamentos.
5. **Operario** (en el celular): entra a **Hoy**. Arriba, en grande, está *Primero: Falta el registro de hoy*, con el botón **Registrar ahora**. Debajo, *También hoy*. No ve la tarea de SUNAT ni la de informes sin leer.
6. **Menú por módulos.** Arriba, lo de todos los días. Debajo, los módulos agrupados en **Producción** y **Gestión**, que se despliegan con sus subopciones (▾):

   | Rol | Arriba | Producción | Gestión |
   |---|---|---|---|
   | Productor | Hoy, Calendario, Alertas | Lote actual ▾, Lotes ▾, Sanidad ▾, Alimento ▾ | Dinero ▾, Granja ▾ |
   | Operario | Hoy, Registro del día, Calendario, Alertas | Lote actual ▾, Sanidad ▾, Alimento ▾, Bioseguridad | — |
   | Veterinario | Mi bandeja, Calendario, Alertas | Lote actual ▾, Sanidad ▾, Alimento ▾, Bioseguridad | — |

7. **Subopciones.** Al pulsar un módulo se despliega y se cierra el que estaba abierto:
   - **Lote actual:** Panel del lote · Registro del día (productor) · Cámara · Comparativo (veterinario).
   - **Lotes:** Lotes · Comparativo. **Granja:** Granjas y galpones · Bioseguridad.
   - **Sanidad:** Vacunas y tratamientos · Revisión de bajas · Laboratorio · Visitas técnicas · Libro de medicamentos · Protocolos.
   - **Alimento:** Plan de alimento · Bodega. **Dinero:** Costos del lote · Compras y ventas (SUNAT).

   Al entrar a una pantalla (también desde una alerta o un enlace), su módulo se abre solo y la subopción queda marcada en amarillo. La cuenta y los ajustes se abren pulsando el **nombre del usuario**, abajo a la izquierda.
8. El veterinario sigue entrando a **Mi bandeja**: es su «Hoy».
9. **En el celular** (o con la ventana angosta), el menú lateral se esconde y abajo aparece una barra fija:
   - Operario: **Hoy · Registrar · Calendario · Más**.
   - Productor: **Hoy · Calendario · Panel · Más**.
   - Veterinario: **Bandeja · Calendario · Sanidad · Más**.

   El botón de la pantalla actual queda marcado en verde. **Más** abre el menú lateral completo. Los mensajes breves aparecen encima de la barra, sin taparla.

Pruebas: `backend\tests\test_agenda.py` (fechas y tareas) y `frontend\e2e\12_hoy_calendario.spec.ts` (pantallas).

### Primeros pasos (cliente nuevo)

En la demostración no aparece porque ya está todo cargado. Para verlo, da de alta un cliente nuevo desde la plataforma (sección 1) y entra con su productor.

1. En **Hoy** aparece **Primeros pasos**, con *0 de 7 listos*, una barra de avance y siete tarjetas en orden. La siguiente que toca está resaltada en verde.
   1. Registra tu granja y sus galpones.
   2. Crea las cuentas de tu equipo (dice cuál falta: veterinario, operario o ambos).
   3. Plan de vacunas y recetas del veterinario (*Lo hace: Veterinario*).
   4. Anota el alimento que tienes en la bodega.
   5. Abre el primer lote.
   6. Anota el primer registro del día (*Lo hace: Operario*).
   7. Guarda el RUC de la empresa (*Opcional*).
2. Nadie marca los pasos a mano: al registrar la granja, la tarjeta 1 pasa a ✓ y se resalta la 2. Lo mismo con las demás.
3. Mientras el cliente no tenga lotes, la guía no se puede ocultar. Después aparece **Ocultar por ahora**. Al completar los obligatorios, la guía desaparece sola.
4. El **veterinario** ve su propia guía en **Mi bandeja**: plan de vacunas, recetas modelo y revisar el umbral de mortalidad (opcional).
5. Las pantallas que necesitan un lote (Panel, Registro, Sanidad…) ofrecen **Ver primeros pasos** mientras no hay ninguno. Varias pantallas vacías ahora traen el botón para empezar, por ejemplo **Registrar granja** en Bodega y Bioseguridad, o **Registrar el día** en el panel.

Pruebas: `backend\tests\test_primeros_pasos.py` y `frontend\e2e\13_primeros_pasos.spec.ts`.

---

## Notas

- **Antes de la presentación:** correr `python -m app.demo_docente` (sección 0). Si algo se desordena durante la prueba, se vuelve a correr y todo queda igual que al inicio.
- **Copias de seguridad.** El sistema hace solo una copia por día (la primera vez que está encendido ese día) en `backend\respaldos\diarios\`: un `.zip` con la base y las evidencias (sin las fotos de la cámara). Guarda las últimas 14. La plataforma las ve en **Cuentas de plataforma → Copias de seguridad**, con **Crear copia ahora** para hacer una antes de una prueba (queda en `backend\respaldos\` y no se borra sola).

  Para volver a una copia, con el sistema apagado (`detener_avismart.bat`), en PowerShell:

  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m app.restaurar_respaldo respaldos\diarios\avismart_AAAAMMDD_HHMMSS_diario.zip
  ```

  Antes de reemplazar nada guarda el estado actual como `…_antes_restaurar.zip`, así que se puede deshacer. Si el sistema está encendido, no restaura y lo avisa.

  Ajustes opcionales en `backend\.env`: `AVISMART_RESPALDOS` (carpeta; en producción, un disco que no sea el del sistema), `AVISMART_RESPALDOS_DIAS` (cuántas diarias guardar), `AVISMART_RESPALDO_FOTOS_CAMARA=true` (incluir las fotos de la cámara) y `AVISMART_RESPALDO_AUTOMATICO=false` (desactivarlas).
- **Base de datos.** Sin `DATABASE_URL` en `backend\.env`, AviSmart usa SQLite (`backend\avismart.db`), como en esta PC. En producción se usa PostgreSQL: `DATABASE_URL=postgresql+psycopg://usuario:clave@servidor:5432/avismart`. Las tablas se crean y se ponen al día solas al encender (migraciones con Alembic, carpeta `backend\migraciones\`); la base anterior quedó marcada con la versión inicial sin perder datos.

  Pasar los datos de esta PC a PostgreSQL (con el sistema apagado y la base de destino vacía; pide la clave):

  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m app.pasar_a_postgresql --destino postgresql+psycopg://avismart@servidor:5432/avismart
  ```

  Copia todo en una sola transacción y compara cuántas filas pasaron de cada tabla. Las evidencias (`backend\adjuntos\`) se copian aparte. Con PostgreSQL, las copias de seguridad llevan `avismart.sql` (de `pg_dump`) y `restaurar_respaldo` la carga con `psql`; si no están en el PATH, se indica su carpeta en `AVISMART_PG_BIN`.

  Si se cambia `app\models.py`, la migración se crea con `.\.venv\Scripts\python.exe -m app.nueva_migracion "qué cambia"` (compara con una base vacía) y se revisa el archivo en `migraciones\versions\`. Las pruebas fallan si el modelo cambió sin migración. Para correr las pruebas contra PostgreSQL: `AVISMART_PRUEBAS_PG=postgresql+psycopg://…/base_de_pruebas` (la base se borra entera).
- **Pruebas de pantallas (Playwright).** En `frontend`, `npm run test:e2e` abre Chrome y recorre los flujos clave: acceso por rol, el registro del día con bajas sobre el umbral → dictamen del veterinario → lo ve el productor, el registro sin señal que se envía solo al volver la conexión y la copia de seguridad de la plataforma. Levantan su propia API con una base temporal nueva (puerto 8110) y la web compilada (puerto 4180): no tocan la base real ni necesitan apagar el sistema. Tardan cerca de un minuto; si algo falla, `npm run test:e2e:informe` muestra el paso, la captura y el recorrido grabado. Las pruebas del backend siguen en `backend` (`python -m unittest discover -s tests`).
- **Otros datos que ya existen:** el cliente **Avicola Ruelas**, con productor, operario y veterinario. En Solicitudes, *Avicola Ruelas* está en **Clientes** y *produjhonel* en **Descartadas**.
- Devolver el umbral de mortalidad a **0,4 %** al terminar, si se cambió.
- Si un lote tiene un tratamiento, no se puede cerrar con una fecha de faena anterior al fin de la carencia. Se compara con la fecha de faena, no con la de hoy.
- Ciclo de una vacuna: **Fecha por aprobar** → (veterinario aprueba) → **Programada / Por aplicar** → (personal registra la aplicación) → **Aplicada · por revisar** → (veterinario da conformidad) → **Conforme**. En cualquiera de las dos revisiones el veterinario puede **observar**. Las vacunas de la incubadora entran directo como **Aplicada · por revisar**, y las que programa el veterinario, como **Por aplicar**.
- Tratamientos: el personal puede registrar lo que ya aplicó (el veterinario lo valida después) o el veterinario lo **indica** y el personal lo **inicia**. La carencia de un tratamiento indicado corre desde que se inicia.
- Alimentación: cada lote nuevo empieza con el plan base (Preinicio, Inicio, Crecimiento, Acabado). Solo el veterinario lo varía y cada cambio queda con su motivo.
- Cada recordatorio de vacuna pertenece a una sola vacuna. Atender uno a mano no lo hace reaparecer, y al cerrar el lote se cierran los que queden abiertos.
- Mientras el envío de correos no esté conectado, los enlaces de confirmación y de recuperación aparecen en pantalla como **"¿Prefieres hacerlo ahora?"**. Con el correo conectado, solo llegan por email.
- El formulario de contacto permite 3 solicitudes cada 15 minutos desde la misma computadora.
