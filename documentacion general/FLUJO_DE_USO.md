# Flujo de uso de AviSmart

## Para qué sirve AviSmart

AviSmart es un sistema web para **granjas de pollos de engorde**, pensado para productores de la región Puno y del resto del Perú. Reemplaza el cuaderno, las hojas sueltas y los mensajes de WhatsApp con un solo lugar donde queda **toda la campaña**: desde la llegada de los pollitos BB hasta la venta.

Con AviSmart el productor y su equipo pueden:

- **Registrar el trabajo diario del galpón** (bajas, alimento, agua y peso) en un minuto, incluso **sin señal de internet**. Lo registrado se envía solo cuando vuelve la conexión.
- **Ver los indicadores al día** sin hacer cálculos: aves vivas, mortalidad, peso promedio, conversión alimenticia, EPEF y la comparación con el manual de la línea genética (peso, ganancia, consumo y conversión). El sistema también predice el peso a la saca.
- **Enterarse a tiempo de los problemas.** El sistema crea **alertas** cuando la mortalidad supera el umbral, la temperatura sale de rango, el lote crece por debajo de la curva, se acaba el alimento o toca una vacuna. Las alertas llegan también por **correo** y **Telegram**.
- **Llevar la sanidad con respaldo del médico veterinario**: vacunas, tratamientos con su tiempo de retiro (carencia), revisión de bajas, visitas técnicas, laboratorio, bioseguridad y libro de medicamentos. Lo que hace el personal lo **valida el veterinario**.
- **Cerrar la campaña con su resultado económico** (ingreso, costos y margen) y descargar los **reportes en PDF y Excel**, incluido el informe sanitario con el uso de antibióticos.
- **SENASA y SUNAT:** el registro sanitario de cada lote para presentar a SENASA, el aviso cuando el laboratorio confirma Newcastle o influenza aviar, y los comprobantes de compras y ventas con su reporte mensual en soles para el contador.
- **Exportar en cualquier momento:** el reporte al día de un lote en curso (PDF y Excel), los registros diarios en CSV y un Excel con todos los lotes de la empresa.
- **Comparar campañas** para saber qué funcionó mejor y en qué galpón.

AviSmart funciona por **clientes** (empresas avícolas). Cada cliente ve solo sus granjas. El **equipo AviSmart (Plataforma)** da de alta a los clientes y les da soporte, pero no ve los datos productivos de las granjas.

### Roles

| Rol | Qué hace en AviSmart |
|---|---|
| **Plataforma** (equipo AviSmart) | Recibe las solicitudes de la web, crea a los clientes, los suspende o reactiva, entra en modo soporte y revisa el uso del sistema y las copias de seguridad. |
| **Productor** (dueño o responsable del cliente) | Administra su empresa: granjas, galpones, lotes, personal, alertas, bodega de alimento, costos del lote, cierre de campaña, reportes y comparativo. |
| **Operario** | Hace el registro diario del galpón, aplica las vacunas y los tratamientos y registra los ingresos de alimento y el conteo de sacos de la bodega. |
| **Médico veterinario** | Revisa las bajas, define vacunas, tratamientos y el plan de alimento, hace las visitas técnicas y valida lo que registra el personal. |

---

## Credenciales

Organización de prueba: *Demostración*.

| Rol | Correo | Clave |
|---|---|---|
| Plataforma (propietario de AviSmart) | Correo personal del propietario | Clave propia, no está guardada en el sistema |
| Productor | `productor@avismart.local` | `avismart123` |
| Operario | `operario@avismart.local` | `avismart123` |
| Médico veterinario | `veterinario@avismart.local` | `avismart123` |

- **Dirección:** `http://127.0.0.1:5173/login`
- **Cambiar de rol:** cerrar sesión con el botón ⇥ (abajo a la izquierda) y entrar con otra cuenta.
- **Restablecer la demostración:** desde `backend`, `.\.venv\Scripts\python.exe -m app.demo_docente`. Vuelve a dejar las tres cuentas de demostración con la clave `avismart123` y rehace los datos de la campaña.
- Las cuentas `@avismart.local` no reciben correos, porque no son buzones reales. Para probar los correos se crea una cuenta con un correo real.
- **Clave de plataforma olvidada:** desde `backend`, `.\.venv\Scripts\python.exe -m app.restablecer_clave --email <correo>` muestra una clave temporal nueva.

---

## Cómo avisa el sistema

En todo el recorrido aparecen tres tipos de mensajes:

| Mensaje | Cómo se ve | Para qué |
|---|---|---|
| **Mensaje breve** | Abajo a la derecha, en verde oscuro, aparece unos segundos y se va solo. **"Listo"** con un ✓ verde si algo salió bien; **"Atención"** en rojo si hubo un error o algo que revisar. | Confirmar una acción: "Copia de seguridad creada.", "Gasto registrado. El costo del lote se actualizó." |
| **Aviso fijo** | Recuadro de color dentro de la pantalla: azul (información), verde (todo bien), ámbar (cuidado) o rojo (problema). Se queda hasta que se resuelve o se cierra con ×. | Pendientes o advertencias: "Completa tu celular con WhatsApp y un correo de respaldo…", "Las copias automáticas están desactivadas." |
| **Alerta** | En la campana 🔔 de arriba (con un número rojo), en la pantalla **Alertas** y, si está configurado, por correo y Telegram. | Problemas del lote que alguien tiene que atender: mortalidad, ambiente, crecimiento, alimento, vacunas, visitas. |

---

## Cómo se recorre el sistema

**La primera pantalla es «Hoy».** El productor y el operario entran a **Hoy**, y el veterinario a **Mi bandeja**, que cumple la misma función. «Hoy» junta lo que hay que hacer en el día y cada tarea tiene un botón que lleva a la pantalla donde se resuelve. Debajo están los **próximos días** y, en el **Calendario**, todo el mes.

**Cada rol ve solo lo que usa.** Arriba está lo de todos los días. Debajo, los módulos se agrupan en **Producción** y **Gestión**, y cada uno se **despliega** con sus subopciones (▾). Solo queda abierto un módulo a la vez, y se abre solo el de la pantalla donde se está, también al llegar desde una alerta o un enlace. La subopción activa se marca en amarillo.

| Rol | Arriba | Producción | Gestión |
|---|---|---|---|
| Productor | Hoy, Calendario, Alertas | Lote actual ▾, Lotes ▾, Sanidad ▾, Alimento ▾ | Dinero ▾, Granja ▾ |
| Operario | Hoy, Registro del día, Calendario, Alertas | Lote actual ▾, Sanidad ▾, Alimento ▾, Bioseguridad | — |
| Médico veterinario | Mi bandeja, Calendario, Alertas | Lote actual ▾, Sanidad ▾, Alimento ▾, Bioseguridad | — |

**Subopciones de cada módulo:**
- **Lote actual:** Panel del lote · Registro del día (productor) · Cámara · Comparativo (veterinario).
- **Lotes** (productor): Lotes · Comparativo.
- **Sanidad:** Vacunas y tratamientos · Revisión de bajas · Laboratorio · Visitas técnicas · Libro de medicamentos · Protocolos.
- **Alimento:** Plan de alimento · Bodega.
- **Dinero** (productor): Costos del lote · Compras y ventas (SUNAT).
- **Granja** (productor): Granjas y galpones · Bioseguridad.

**Menú del usuario.** Al pulsar su nombre, abajo a la izquierda, se abren su cuenta y los ajustes: **Personal y ajustes** (productor), **Parámetros y cuenta** (veterinario) o **Mi cuenta** (operario), y **Notificaciones**. Al lado está el botón para cerrar sesión.

En este documento, *Módulo › Subopción* indica dónde está cada pantalla en el menú (por ejemplo, *Sanidad › Revisión de bajas*).

**En el celular**, el menú lateral se esconde y abajo queda una **barra fija** con los accesos de todos los días. El botón **Más** de esa barra abre el menú lateral completo:

| Rol | Barra de abajo |
|---|---|
| Operario | Hoy · Registrar · Calendario · Más |
| Productor | Hoy · Calendario · Panel · Más |
| Médico veterinario | Bandeja · Calendario · Sanidad · Más |

---

## Etapa A · Llegada de un cliente nuevo

### Paso 1 · El interesado envía una solicitud

**Quién:** el interesado, sin cuenta. **Dónde:** web pública → **Contacto**.

**Qué hace:**
1. Abre la web de AviSmart y entra en **Contacto** ("Hablemos sobre tu granja avícola.").
2. Llena el formulario **"Cuéntanos sobre tu operación"**:
   - **Nombre completo \***
   - **Correo electrónico \***
   - **Celular (opcional):** 9 dígitos que empiecen con 9.
   - **Empresa o granja avícola:** se aceptan nombres en quechua, aimara o con siglas, como "Avícola Qhapaq Ñan" o "Avicola G y L E.I.R.L.".
   - **País \*:** Perú. Por ahora solo se atiende en Perú.
   - **Número de aves por ciclo:** Menos de 5 000 / 5 000 a 20 000.
   - **Motivo \*:** Consulta comercial / Soporte técnico / Alianza o integración.
   - **Plan de interés:** Aún no lo sé / Básico.
   - **Mensaje \***
3. Pulsa **Enviar solicitud**.

**Qué le aparece:**
- La pantalla **"Revisa tu correo"**: *"Enviamos un enlace de confirmación a …. Ábrelo en las próximas … horas para que tu solicitud llegue a nuestro equipo."* Debajo: *"¿No lo ves? Revisa la carpeta de spam o promociones."*
- Si escribe mal un dato, el formulario se lo indica en rojo y no deja enviar. Por ejemplo:
  - un correo con un dominio que no existe → *"El dominio del correo no existe o no recibe mensajes"*;
  - un correo temporal → *"No se aceptan correos temporales o desechables"*;
  - un celular mal escrito → *"El celular debe tener 9 dígitos y empezar con 9…"*.

### Paso 2 · El interesado confirma su correo

**Quién:** el interesado. **Dónde:** su bandeja de correo.

**Qué hace:** abre el correo de AviSmart y pulsa el enlace de confirmación.

**Qué le aparece:** la pantalla **"¡Correo confirmado!"**. Si vuelve a abrir el mismo enlace, aparece *"El enlace no es válido o ya fue usado"*.

> Mientras no confirme su correo, la solicitud **no le llega** a la plataforma. Así se evitan solicitudes falsas.

**Qué le llega al equipo AviSmart en ese momento:**
- Un mensaje de **Telegram** al canal de la plataforma: *"AviSmart — Nueva solicitud"*, con la empresa, el nombre, el correo y el mensaje.
- Un **correo** a las cuentas de plataforma: *"Nueva solicitud en AviSmart: …"*.

### Paso 3 · La plataforma revisa la solicitud

**Quién:** Plataforma. **Dónde:** **Solicitudes**.

**Qué hace:**
1. Entra con su cuenta. En el menú, **Solicitudes** muestra un número rojo con las solicitudes nuevas.
2. Abre la solicitud en la pestaña **Nuevas**.
3. Habla con el interesado con los enlaces **llamar** o **WhatsApp** que salen junto al celular.
4. Pulsa **Marcar contactada**. La solicitud pasa a la pestaña **Contactadas**.

**Qué le aparece:** los datos completos de la solicitud y, según el caso:
- Si el correo ya pertenece a un cliente: *"· ya es cliente: …"* en la lista, el aviso *"Este correo ya tiene una cuenta en el cliente …"* y el botón **Ver cliente** en lugar de **Convertir en cliente**.
- Las solicitudes que el antispam considera dudosas van a la pestaña **Sospechosas**, con los botones **Es legítima** y **Descartar**.

| Pestaña | Qué hay |
|---|---|
| Nuevas | Solicitudes sin atender |
| Contactadas | Ya se habló con la persona |
| Clientes | Las que ya son clientes vigentes |
| Descartadas | Descartadas y clientes dados de baja |
| Todas | Historial completo |
| Sospechosas | Separadas por el antispam |

### Paso 4 · La plataforma crea el cliente

**Quién:** Plataforma. **Dónde:** **Solicitudes** → solicitud → **Convertir en cliente**.

**Qué hace:**
1. Pulsa **Convertir en cliente**. Se abre el formulario con los datos de la solicitud ya llenos:
   - **Organización → Nombre del cliente** (el nombre de la empresa);
   - **Productor responsable → Nombre completo, Correo, Celular con WhatsApp (opcional), Correo de respaldo (opcional)**.
2. Revisa el correo del productor. Si quien escribió fue un empleado, lo cambia por el del dueño.
3. Pulsa **Crear cliente**.

**Qué le aparece:**
- Un recuadro **"Se muestra solo esta vez"** con el **Usuario** y la **Clave temporal** del productor. Tiene un botón para copiarlos, y al copiar sale el mensaje *"Credencial copiada. Entrégala por un canal privado."*
- La **ficha del cliente**, con los botones **Entrar como soporte** y **Suspender**. Si el contacto lo hizo otra persona, sale el aviso *"Origen: solicitud de … El contacto inicial lo hizo otra persona, no el productor."*
- La solicitud pasa a la pestaña **Clientes**.

**Qué le llega al productor:** el correo **"Bienvenido a AviSmart: tus datos de acceso"**, con su correo, su clave temporal y el botón **Entrar a AviSmart**.

---

## Etapa B · Preparación del cliente

### Paso 5 · Primer ingreso del productor

**Quién:** Productor. **Dónde:** **Login** (`/login`, "Tus galpones, en un solo lugar.").

**Qué hace:**
1. Escribe su **Correo** y la **clave temporal** y pulsa **Iniciar sesión**.
2. El sistema lo lleva a **Cambiar clave** ("Protege tu acceso."): escribe la clave temporal, la nueva clave y la confirmación, y pulsa **Guardar nueva clave**. La clave debe tener entre 8 y 15 caracteres, con letras, números y símbolos.

**Qué le aparece:**
- Si la clave no cumple: *"Las nuevas claves no coinciden"* o *"La clave no puede empezar ni terminar con espacios"*. Si Bloq Mayús está activado, sale el aviso *"Bloq Mayús está activado"*. El ojo 👁 muestra la clave.
- Si se equivoca de clave al entrar 4 veces: *"Te queda 1 intento antes de un bloqueo temporal"*. A la 6.ª vez: *"Demasiados intentos fallidos. Espera 15 minutos o usa «¿Olvidaste tu clave?»"*.
- Al cambiar la clave le llega el correo **"Tu clave de AviSmart fue cambiada"**, con el WhatsApp de emergencia por si no fue él.
- Ya dentro, **Hoy** muestra la guía **Primeros pasos**: *0 de 7 listos*, con una barra de avance y una tarjeta por paso, cada una con su botón:
  1. Registra tu granja y sus galpones.
  2. Crea las cuentas de tu equipo.
  3. Plan de vacunas y recetas del veterinario (*Lo hace: Veterinario*).
  4. Anota el alimento que tienes en la bodega.
  5. Abre el primer lote.
  6. Anota el primer registro del día (*Lo hace: Operario*).
  7. Guarda el RUC de la empresa (*Opcional*).

  Los pasos se marcan solos (✓) a medida que se cargan los datos, y la tarjeta que sigue queda resaltada. Mientras no haya lotes, la guía no se oculta. Después se puede **Ocultar por ahora**, y desaparece sola al completar los pasos obligatorios. En este documento, esas tarjetas son los pasos 6, 7, 9, 16 (bodega), 10 y 11.
- Las pantallas que necesitan un lote (Panel, Registro, Sanidad…) dicen **"Todavía no hay lotes"** con los botones **Ver primeros pasos**, **Granjas y galpones** y **Abrir lote**.
- Arriba, el aviso azul *"Completa tu celular con WhatsApp y un correo de respaldo… Completar ahora"*. Se puede posponer con ×.

### Paso 6 · Registrar la granja y los galpones

**Quién:** Productor. **Dónde:** **Granja › Granjas y galpones**.

**Qué hace:**
1. La pantalla dice **"Registra tu primera granja avícola"**. Pulsa **Nueva granja avícola**, escribe el **Nombre** y elige **Departamento**, **Provincia** y **Distrito**. Marca el punto de la granja en el **mapa**. Si la granja ya tiene su **Registro SENASA** (registro o autorización sanitaria), lo anota en ese campo (opcional); sale en el registro sanitario de cada lote.
2. Agrega los galpones: cada uno con su **Capacidad (aves)**. Se numeran solos: *Galpón 01*, *Galpón 02*…
3. Opcional: en la columna **Sensor**, pulsa **Activar sensor** si el galpón tiene el equipo de temperatura y humedad.

**Qué le aparece:**
- La granja con su ubicación, *Reg. SENASA …* (o *Sin registro SENASA*) y el enlace **Cómo llegar**, y cada galpón como *Libre* u *Ocupado*.
- La altitud de la granja, calculada con sus coordenadas (se usa en el Panel).
- Si activa el sensor: la **dirección** y la **clave** del equipo (`avs_…`), con el aviso de que se muestran solo esta vez. Luego la columna Sensor dice *En línea · hace 1 min* o *Sin señal*.

### Paso 7 · Crear las cuentas del equipo

**Quién:** Productor. **Dónde:** **Personal y ajustes** (menú del usuario, abajo a la izquierda).

**Qué hace:**
1. En **Personal autorizado**, pulsa **Nueva cuenta**.
2. Escribe el **Nombre completo** y el **Correo**, y elige el **Rol**: *Operario* o *Médico veterinario*. Se aceptan abreviaturas como "Dra. Ana Pérez" o "Ing. Luis Mamani".
3. Entrega a cada persona su clave temporal por un canal privado.

**Qué le aparece:**
- El recuadro **"Se muestra solo esta vez"** con el usuario y la clave temporal de la nueva cuenta. La persona recibe además el correo de bienvenida con sus datos.
- Si el correo tiene ñ o tildes: *"El correo no es válido. Revisa que no tenga espacios, tildes ni ñ"*.

### Paso 8 · Configurar los avisos (correo y Telegram)

**Quién:** cada persona; el chat de alertas, solo el Productor. **Dónde:** menú del usuario (abajo a la izquierda) → **Notificaciones**.

**Qué hace:**
1. **Mi Telegram (cada persona):** pulsa **Vincular mi Telegram** y abre el enlace que aparece; Telegram abre el bot y basta con pulsar **Iniciar**. Si el código no se envía solo, lo escribe en el chat. La pantalla se actualiza sola.
2. **Alertas por correo:** marca qué tipos de alerta quiere recibir y pulsa **Guardar preferencias**. Si no elige nada, vale lo de su rol: el productor recibe todas, el veterinario salud, vacunas y visitas, y el operario ninguna.
3. **Alertas por Telegram (productor):** pulsa **Vincular Telegram**. Aparece un **código**. Lo envía al bot **@AviSmart_alertas_bot** desde el chat o grupo donde quiere recibir las alertas y pulsa **Ya lo envié**.

**Qué le aparece:**
- Mi Telegram: *"Telegram vinculado. Ya puedes escribirle al bot."*, y en el chat *"Listo, … Tu Telegram quedó vinculado a tu cuenta de …"* con la lista de lo que puede hacer según su rol. Un chat es de una sola persona, y el código vence a los 30 minutos.
- Correo: *"Listo. Estas alertas llegarán a tu correo."*
- Alertas por Telegram: *"Chat vinculado. Las alertas de tus lotes llegarán ahí."*, y en el chat el mensaje *"AviSmart: este chat quedó vinculado a …"*. Con **Enviar mensaje de prueba** comprueba que llega.
- Las alertas que salen juntas (por ejemplo, mortalidad y ambiente del mismo registro) llegan en **un solo correo**, con el botón **Ver alertas**.

### Paso 9 · El veterinario prepara los planes sanitarios

**Quién:** Médico veterinario. **Dónde:** **Sanidad › Protocolos** y **Parámetros y cuenta** (menú del usuario).

**Qué hace:**
1. **Plan de vacunación:** define las vacunas y el día de cada una (por ejemplo, Gumboro y bronquitis el día 14 y Newcastle La Sota el 18) y pulsa **Guardar plan**. Si está vacío, **Partir del calendario base** lo llena con el catálogo.
2. **Nuevo protocolo:** guarda recetas modelo (diagnóstico, medicamento, dosis, vía, días, carencia e indicaciones) para usarlas luego con un clic.
3. **Umbral de mortalidad diaria:** lo ajusta si hace falta. El valor por defecto es 0,4 % de las aves vivas.
4. **Meta de mortalidad a la saca** (Parámetros y cuenta → *Parámetros de alerta*): el % de pollitos que se espera perder hasta la saca (5 % por defecto, de 1 a 15 %). Solo se usa mientras la granja no tenga lotes cerrados para comparar.

**Qué le aparece:**
- En **Mi bandeja**, su propia guía de **Primeros pasos**: plan de vacunas, recetas modelo y revisar el umbral (opcional). Se marca sola al guardar cada cosa.
- Si pone una carencia menor que la de la etiqueta: *"La carencia de … es de al menos N días según su etiqueta"*.
- Al cambiar el umbral: *"Umbral actualizado. El próximo registro del día lo va a usar."*

---

## Etapa C · La campaña día a día

### Paso 10 · Abrir el lote (llegada de los pollitos)

**Quién:** Productor. **Dónde:** **Lotes → Abrir lote**.

**Qué hace:** llena el formulario por secciones:
1. **Galpón y línea:** **Galpón** y **Línea genética** (Cobb 500, Ross 308, Hubbard…).
2. **Origen de los pollitos:** **Incubadora o proveedor** (de la lista o escrito), **N.º de guía de remisión** y **Fecha de llegada**.
3. **Vacunas de la incubadora:** marca las que ya traen los pollitos (por ejemplo, Marek).
4. **Recepción:** **Pollitos recibidos (según guía)**, **Muertos o descartados al llegar**, **Sexo**, **Peso promedio al llegar (g)**, **Precio por pollito (S/)** y **Observaciones de la recepción**.
5. **Meta de la campaña:** **Edad de saca prevista (días)** y **Peso objetivo de venta (g)**. La ayuda sugiere el peso de la curva para esa edad, con el botón **Usar este peso**.
6. **Evidencias:** adjunta la foto o el PDF de la **guía de remisión** (obligatoria; sin ella sale *"Adjunta la foto o el PDF de la guía de remisión… para abrir el lote."*). Opcional: fotos del galpón preparado, el certificado de vacunación y la recepción.
7. Pulsa **Abrir lote**.

**Qué le aparece:**
- *"Listo · Lote … abierto en Galpón 01. Se programaron N vacunas del plan del veterinario."*
- El lote en **Lotes → Activos**, y el galpón pasa a *Ocupado*.
- Las vacunas del plan quedan como **Por aplicar**, las de la incubadora como **Aplicada · por revisar**, y el plan de alimento empieza con sus fases (Preinicio, Inicio, Crecimiento, Acabado).
- Si el galpón no terminó su limpieza, el aviso ámbar *"Vacío sanitario: …"*. No impide abrir el lote: la decisión es del productor.
- Si falta un galpón libre: *"Primero registra un galpón"*.

### Paso 11 · Registro del día

**Quién:** Operario (también el productor). **Dónde:** **Registro del día**. Desde **Hoy**, la tarjeta *"Primero: Falta el registro de hoy"* tiene el botón **Registrar ahora**; en el celular, el botón **Registrar** de la barra de abajo.

**Qué hace:** cada día llena las secciones:
1. **Fecha:** **Día que se registra** (viene con hoy).
2. **Bajas:** **Aves muertas** y **De ellas, sacrificadas**. Opcional: fotos de las bajas.
3. **Consumo:** **Alimento (sacos de 50 kg)** (con **Anotar en kilos** si se prefiere), **Tipo de alimento** (ya viene con la fase del plan, por ejemplo *Acabado*), **Agua (L)** y **Horas de luz** (opcional). Opcional: fotos de los sacos, la balanza o el medidor.
4. **Pesaje:** en **grupo** (aves y kilos), **ave por ave**, **machos y hembras** o con la **balanza automática**. El sistema sugiere *En grupo* hasta el día 21 y *Ave por ave* desde el 21. El **pesaje es diario y obligatorio**: sin peso, el registro no se guarda (*"Falta el peso promedio de la muestra: el pesaje es diario…"*). Solo el día de llegada puede quedar sin peso. Con el peso de cada día se calcula la conversión diaria.
5. Pulsa **Guardar registro**.

**Qué le aparece:**
- Al costado, la **Referencia del lote**: día de vida, aves vivas, peso esperado hoy, umbral de mortalidad, último registro y último pesaje.
- Al guardar, *"Listo · Registro guardado."*. Si el registro generó alertas, dice *"Registro guardado con N alerta(s)."* y aparecen en la campana.
- Si un dato no es posible, se rechaza con el motivo. Por ejemplo, 500 g a los 40 días → *"Un peso promedio de 500 g no es posible para un pollo de 40 días…"*.
- **Sin señal:** arriba aparece *"Sin conexión. Puedes seguir con el registro del día…"*. Al guardar: *"Sin señal: el registro quedó guardado en este equipo."* y *"1 registro espera señal"* con el botón **Enviar ahora**. Cuando vuelve la señal se envía solo: *"Se envió el registro que estaba guardado en el equipo"*.

**Por Telegram** (con **Mi Telegram** vinculado):
1. **Pregunta por pregunta:** escribe **/registro**. El bot pregunta las aves muertas, los sacos de alimento (o kilos, si se escribe *"225 kg"*), el agua y el peso promedio (*"El pesaje es diario: hay que anotar el peso de hoy."*). Solo el día de llegada aparece el botón **No se pesó hoy**. Si el lote tiene varios galpones, primero pregunta de cuál.
2. **En un solo mensaje:** por ejemplo *"murieron 3, 4 sacos y medio, agua 380"* o abreviado *"m3 s4.5 a380 p1450"*. Para elegir el galpón se escribe *"galpón 2"* o *"lote 2"* (es el lote en campaña de ese galpón). Si empieza con *"ayer"*, el registro es del día anterior. Lo que falta, el bot lo pregunta.
3. El bot muestra la **ficha** con los datos y los botones **Guardar**, **Corregir** y **Cancelar**.

**Qué le aparece:**
- *"Registro guardado. Granja · Galpón 01, hoy."* y, si se generaron, las alertas del registro, que también llegan al chat de alertas.
- Se aplican las mismas reglas que en la web. Por ejemplo, *"No se guardó: Las aves muertas (4000) superan las aves vivas del lote (2997)."*, con los botones para corregir. Si un mensaje corto no trae el peso, el bot lo pide antes de mostrar la ficha.
- Si el día ya tiene registro: *"El registro de hoy de Galpón 01 ya está guardado. Si hay que corregirlo, hazlo en AviSmart."*

**Corregir un registro ya guardado** (en **Panel del lote → Últimos días**, botón **Corregir** de cada día):
- **Dentro de las 24 horas** desde que se guardó, lo corrigen el operario o el productor. El motivo es opcional.
- **Pasadas las 24 horas**, solo el productor, y con **motivo obligatorio**. El operario ve un guion en lugar del botón.
- Se corrigen bajas, sacrificadas, alimento (en sacos o kg, como se anotó), agua y peso. El peso que sale de una muestra ave por ave no se cambia a mano. Con el lote cerrado no se corrige: sus datos ya forman parte del cierre.
- Se aplican las mismas reglas que al registrar. Si el valor nuevo supera un umbral (por ejemplo, más bajas), se crea la alerta que corresponda.
- Cada corrección queda en el **historial** del registro: qué dato cambió (antes → después), quién, cuándo y su motivo. El día corregido muestra la marca *"corregido"*. El veterinario puede ver el historial, pero no corrige.

### Paso 11b · «Hoy» y el calendario

**Quién:** Productor y operario (el veterinario usa **Mi bandeja**). **Dónde:** **Hoy** y **Calendario**.

**Qué le aparece en Hoy:**
- Arriba: granja, galpón y línea, *Hoy · día N*, la fecha y *Saca en N días*. Al productor también le muestra aves vivas, mortalidad, último peso y conversión ajustada.
- **Para hoy**, de lo urgente (punto rojo) a lo informativo (punto gris). Cada tarea lleva un botón a su pantalla:
  - Falta el registro de hoy: **Registrar ahora** (operario) o **Ver registro** (productor).
  - Alertas abiertas que atiende el personal: **Atender**. Las del veterinario van a su bandeja.
  - Vacuna programada para hoy o atrasada: **Registrar aplicación**.
  - Tratamiento indicado por el veterinario sin iniciar: **Iniciar**.
  - Saca en 3 días o menos, diciendo si la carencia ya terminó o termina después de la saca: **Preparar cierre** (productor). Si la fecha de saca ya pasó: **Cerrar el lote**.
  - Cambio de fase de alimento hoy o mañana: **Ver bodega**.
  - Alimento en la bodega para pocos días (en rojo) o cuántos sacos quedan: **Ver bodega**.
  - Visita del veterinario hoy o mañana: **Ver visitas**.
  - Solo el productor:
    - Informes de visita sin leer: **Leer**.
    - Compras o ventas del mes sin comprobante: **Anotar** (SUNAT).
    - Inspección de bioseguridad atrasada: **Inspeccionar**.
  - Galpón vaciado hace poco sin limpieza registrada: **Registrar limpieza**.
- **Próximos días:** lo programado para los 7 días siguientes, agrupado por día (*Mañana*, *Miércoles 9*…), con **Ver calendario**.
- El operario, en el celular, ve primero y en grande *"Primero: Falta el registro de hoy"* y debajo *"También hoy"*.

**Qué le aparece en el Calendario:**
- Vista **Mes** (de lunes a domingo) o **Agenda** (lista por día; en el celular se abre así). Con **‹ ›** se cambia de mes y con **Hoy** se vuelve al mes actual.
- Colores por tipo: **Producción** (verde), **Sanidad** (azul), **Alimento** (amarillo) y **Bioseguridad** (gris). Arriba se puede ocultar un tipo y, con varios galpones, elegir uno.
- Al tocar un día se ve su detalle a la derecha, con **Abrir**, que lleva a la pantalla correspondiente.
- **Nadie carga eventos a mano.** Salen de los datos del lote:

  | Tipo | De dónde salen |
  |---|---|
  | Producción | Ingreso de los pollitos, saca prevista (edad de saca del lote) y cierre |
  | Sanidad | Vacunas (fecha propuesta, aprobada o aplicada), inicio de cada tratamiento y fin de su carencia, visitas, muestras enviadas con el resultado esperado (7 días) o recibido, y vencimiento de medicamentos con existencias |
  | Alimento | El día en que empieza cada fase del plan de alimento |
  | Bioseguridad | Inspecciones hechas y la próxima recomendada (cada 30 días), inicio del vacío y *Galpón listo para otro lote* (14 días después de la saca) |

### Paso 12 · Ver cómo va el lote

**Quién:** Productor (y el veterinario). **Dónde:** **Panel del lote**.

**Qué hace:** revisa el lote cada día. Pasa el mouse por los **?** para ver qué significa cada indicador.

**Qué le aparece** (mientras el lote está en campaña, el panel se actualiza solo cada minuto y al volver a la pestaña; arriba dice *"en vivo, actualizado a las…"*):
- **Indicadores:** aves vivas y bajas, mortalidad acumulada (%), peso promedio, conversión alimenticia y EPEF. La conversión grande está **ajustada por mortalidad**: cuenta también lo que habían ganado las aves que murieron, con su peso estimado según los pesajes del lote. Debajo va la **común (sin ajustar)**, donde el alimento de las aves muertas cuenta como perdido; la diferencia entre las dos es lo que cuesta la mortalidad. Ambas se miden al día del último pesaje, con el alimento y las aves vivas de ese día. El EPEF usa la común, que es la fórmula estándar. El comparativo y los reportes de cierre muestran las dos. Además, **últimos 7 días**: la conversión ajustada solo con el alimento y la ganancia de la última semana, para ver si el lote mejora o empeora ahora (no se muestra la de un solo día: unos gramos de diferencia en la muestra la cambian demasiado).
- **Últimos días:** cada día con su columna **FCR**, la conversión ajustada acumulada a ese día.
- **Gráfico de crecimiento:** la curva real del lote frente a la esperada de su línea genética.
- **Clima del galpón:** temperatura y humedad, con el rango ideal para la edad. Si hay sensor, dice *"sensor del galpón"* y muestra el aire (CO₂ y amoníaco). Se puede anotar una lectura a mano con **Lectura**.
- **Predicción a la saca:** peso estimado, su rango, la diferencia con la meta, la mortalidad final y la **conversión a la saca**. La conversión proyectada suma el alimento ya dado y el que falta: el consumo diario del manual para cada edad, ajustado por cuánto come el lote frente al manual en los últimos 7 días y por las aves que irán quedando. Se divide entre los kilos que habrán ganado con el peso proyectado. El número grande está ajustado por mortalidad; debajo van la común, el valor del manual a esa edad con la diferencia en % (calculado en la base del manual, solo si no faltan días de registro) y los kilos de alimento que faltan. El bot lo muestra en **/peso**.
- **Pesaje del lote:** ganancia diaria frente a la curva, uniformidad (CV) e histograma de la última muestra.
- **Frente al estándar de la línea:** peso (el día que se pesó), ganancia diaria, consumo por ave al día, consumo acumulado por ave y conversión, cada uno junto al valor del manual oficial de la línea (Ross 308, Cobb 500, Arbor Acres o Hubbard) y su diferencia en %. El consumo y la conversión se calculan como el manual: por ave viva y con el peso de llegada; por eso esa conversión puede diferir de la del indicador, que es la real de la granja. Si faltan días de registro, el consumo acumulado y la conversión no se comparan y el bloque lo avisa. La mortalidad no se compara: los manuales no publican un objetivo.
- **Mortalidad por edad:** cada semana de vida con su mortalidad real y la esperada, la diferencia en puntos (en rojo si la real es mayor) y las dos acumuladas. Lo esperado es el **promedio de los lotes cerrados de la misma granja a la misma edad**; si la granja todavía no tiene lotes cerrados que lleguen a esa edad, se usa la **meta del veterinario**, repartida como suele pasar en engorde (cerca del 30 % de las bajas en la primera semana y otra subida al final). El indicador de mortalidad acumulada muestra debajo *"esperada al día N: X %"*. Los reportes de cierre (PDF y Excel) traen la misma tabla.
- **Atención:** lo pendiente del día (alertas abiertas, alimento por acabarse).

**Por Telegram:** desde el chat con el bot, cada persona consulta todos los lotes activos de su granja:

| Comando | Qué responde | Quién |
|---|---|---|
| **/resumen** | Día de vida, aves vivas, mortalidad acumulada y la esperada a esa edad, peso frente al manual de la línea (el día que se pesó), conversión, si falta el registro de hoy y las alertas abiertas | Todos |
| **/peso** | Peso, ganancia diaria, consumo por ave y conversión frente al manual de la línea, y proyección a la saca | Todos |
| **/alimento** | Sacos y kilos que quedan en la bodega, consumo diario y para cuántos días alcanza | Todos |
| **/alertas** | Las alertas abiertas (hasta 10) | Todos |
| **/costos** | Costo acumulado, costo por kilo vivo y proyección a la saca | Solo el productor |

El veterinario consulta, pero no registra. Si escribe **/registro**, el bot responde *"El registro del día lo anotan el productor y el operario…"*. **/desvincular** desconecta ese Telegram de la cuenta.

### Paso 13 · Atender las alertas

**Quién:** Productor (las de salud, el veterinario). **Dónde:** campana 🔔 → **Alertas**.

**Qué hace:**
1. Abre la alerta, escribe qué se hizo (por ejemplo, "Se abrieron cortinas") y pulsa **Marcar atendida**.
2. Revisa el historial en la pestaña **Atendidas**.

**Qué le aparece:**
- Tipos de alerta: **Salud** (mortalidad sobre el umbral, oxígeno en descenso, laboratorio positivo), **Ambiente** (temperatura, CO₂ o amoníaco fuera de rango), **Crecimiento** (*"Lote disparejo…"*, *"Ganancia diaria de … g en los últimos … días…"*), **Alimento** (*"Almacén de sacos: alimento para 2,5 días. Quedan … kg… Haz el pedido."*), **Vacuna** y **Visita**.
- En cada alerta, quién la atendió y qué hizo, y el estado del correo: *enviado*, *no se pudo enviar*, *nadie la pidió por correo* o *envío no activo*.
- Las de salud las atiende el veterinario. El productor las ve con el botón **Ver**.
- **Aviso a SENASA:** si el laboratorio da **positivo a Newcastle o a influenza aviar** (PCR, cultivo o histopatología), la alerta dice *"Notificar a SENASA: … es de notificación obligatoria: comunícalo a la oficina de SENASA de tu zona…"*. El veterinario la atiende anotando la fecha y el medio del aviso, y queda en el registro sanitario del lote (*Avisos a SENASA*). La serología no la dispara: en un lote vacunado los títulos de Newcastle salen altos.

### Paso 13b · El personal envía las bajas al veterinario

**Quién:** Operario o productor. **Dónde:** **Revisión de bajas** (también desde el aviso del **Registro del día**: *Enviar las bajas al veterinario*).

**Qué hace:**
1. En la pestaña **Todos**, en el día con bajas, pulsa **Enviar al veterinario**.
2. Marca lo que vio en las aves (*Abdomen hinchado o con líquido*, *Muertas de espaldas, sin signos antes*, *Respiran con ruido…*, *Diarrea o heces con sangre*, *Cresta o patas moradas*, etc.), escribe una **Nota para el veterinario** (dónde estaban, desde cuándo…) y agrega fotos.
3. Pulsa **Enviar al veterinario**.

**Qué le aparece:**
- El día muestra *"Enviado al veterinario por … "* con los signos y la nota. Al veterinario le llega una alerta de salud (y por Telegram o correo, si están activos).
- Si no marca nada ni escribe una nota: *"Marca lo que viste en las aves o descríbelo en la nota"*. Un día se envía una sola vez.
- Los días que superan el umbral de mortalidad le llegan al veterinario solos, sin necesidad de enviarlos.

### Paso 14 · El veterinario revisa las bajas y determina la causa

**Quién:** Médico veterinario. **Dónde:** **Mi bandeja** (su primera pantalla) → **Revisión de bajas**.

**Qué hace:**
1. En **Mi bandeja** ve sus pendientes por lote. Primero aparecen los días con bajas por revisar (sobre el umbral o enviadas por el personal); luego las causas por confirmar, alertas de salud, tratamientos por validar, fechas de vacuna por aprobar, vacunas por dar conformidad, oximetría atrasada, muestras sin resultado y medicamentos por vencer.
2. Toca un pendiente y se abre la pantalla que corresponde.
3. En **Revisión de bajas → Por revisar**, ve lo que reportó el personal y sus fotos, pulsa **Evaluar** y elige un dictamen:
   - **Mortalidad normal** + causa probable (por ejemplo, *Síndrome ascítico (mal de altura)*);
   - **Requiere visita** + causa probable + fecha de la visita;
   - **Posible brote** + causa probable + indicaciones (por ejemplo, "Aislar el galpón…").
4. Elige **cómo se confirma la causa**:
   - **Por las fotos y el reporte**: la causa queda confirmada en el acto;
   - **Con pruebas de laboratorio**: análisis, prueba, cantidad de muestras y laboratorio. La muestra queda en **Laboratorio**, unida a ese día;
   - con *Requiere visita*, siempre se confirma con la **visita al galpón**.
5. Cuando anota el resultado en **Laboratorio** o el informe de la visita, el día aparece en **Causa por confirmar** con el botón **Confirmar causa**: elige la causa confirmada (puede ser otra distinta de la probable) y escribe **Lo que mostraron las pruebas**.
6. Para los días con bajas normales que nadie envió usa **Dar por normales**, que los deja revisados de una vez.

**Qué le aparece:**
- El día pasa a **Revisados** y las alertas de ese día (mortalidad o bajas enviadas) se cierran solas.
- Mientras espera las pruebas: *"Causa probable: … · con pruebas de laboratorio"* y *"esperando resultado"*. Si intenta confirmar antes: *"Todavía no está el resultado del laboratorio"* o *"Primero registra el informe de la visita"*.
- Al confirmar: *"Causa confirmada: … · por laboratorio"* y al productor le llega una alerta de salud con la causa.
- *Requiere visita* → al productor le llega la alerta **Visita** con la fecha.
- *Posible brote* → alerta de **Salud** al productor y al personal, y se abre **Indicar tratamiento** con el diagnóstico ya escrito.
- En el **Panel**, la columna *Revisión del veterinario* muestra el dictamen, y el bloque **Bajas por causa** muestra cuántas aves murieron por cada causa, qué % del total, cuántas están confirmadas y cuántas solo probables, más las que siguen sin dictamen. El mismo bloque está al pie de **Revisión de bajas** y en los reportes de cierre (PDF y la hoja *Bajas por causa* del Excel).

### Paso 15 · Vacunas y tratamientos

**Quién:** Veterinario y Operario. **Dónde:** **Vacunas y tratamientos**.

**Vacunas, paso a paso:**

| Estado | Quién actúa | Qué hace |
|---|---|---|
| **Fecha por aprobar** | Veterinario | Aprueba la fecha que propuso el productor o el operario. |
| **Por aplicar** | Operario | Aplica la vacuna y pulsa **Registrar aplicación**. |
| **Aplicada · por revisar** | Veterinario | Pulsa **Revisar**, escribe su nota y pulsa **Dar conformidad**. |
| **Conforme** | — | Terminada. |

Las vacunas que programa el veterinario entran directo como **Por aplicar**, y las de la incubadora como **Aplicada · por revisar**. En cualquier revisión el veterinario puede **observar**.

**Tratamientos:**
1. El veterinario pulsa **Indicar tratamiento** (o **Usar un protocolo**): medicamento, dosis, vía, desde cuándo, días, carencia, número de aves y diagnóstico.
2. Al operario le llega el aviso azul *"El veterinario indicó …"*. En la tabla pulsa **Iniciar**, pone la fecha y pulsa **Iniciar tratamiento**.
3. También se puede registrar un tratamiento que el personal ya aplicó, con *¿Por qué se aplicó?*; el veterinario lo valida después.

**Qué aparece:**
- El tratamiento como **Indicado · por iniciar** y luego **Conforme**, con su carencia corriendo desde que se inicia.
- **Uso de antibióticos** arriba de la pantalla: el TI100 del lote, cuántos tratamientos con antibiótico hubo y cuántos son de uso restringido (AMEG).
- **Oximetría** (veterinario): la lista semanal de SpO₂. Si baja 5 puntos o más, al productor le llega la alerta *"Oxígeno en sangre en descenso…"*.

### Paso 16 · Alimentación, bodega y costos

**Quién:** Veterinario (plan); Productor y Operario (bodega); solo el Productor (costos). **Dónde:** **Alimento › Plan de alimento** y **Alimento › Bodega**, y **Dinero › Costos del lote**.

**Plan de alimento:** el veterinario pulsa **Variar plan**, cambia la fase o el producto y escribe el motivo. Los demás lo ven en modo consulta. Aparece el plan con la fase de hoy marcada y el historial de cambios con su motivo.

**Bodega de alimento.** Cada granja tiene su bodega de sacos (al crear la granja ya viene una, *Almacén de sacos*). Los galpones sacan de ella y el registro diario la va descontando sola.

1. **Registrar ingreso** (productor u operario): fecha, tipo de alimento (preinicio, inicio, crecimiento, acabado), **sacos** (o kilos con **Anotar en kilos**), costo total (opcional), proveedor y guía.
2. **Contar sacos** (productor u operario): anota los sacos que hay de cada tipo. El sistema muestra al lado lo que debería haber, y la diferencia queda como **ajuste** (por ejemplo, un saco roto o mojado).
3. **Nueva bodega** o **Editar** (productor): nombre, kilos por saco, capacidad y los **galpones que sacan de aquí**. Una bodega con alimento no se puede desactivar.
4. En el **Registro diario**, el alimento se anota en **sacos de 50 kg** (el sistema muestra los kilos debajo). Si se prefiere, **Anotar en kilos**.

**Qué aparece:**
- *"Listo · Ingreso registrado en …"* y *"Listo · Conteo guardado. Las diferencias quedaron como ajuste."*
- Por bodega: sacos y kilos que quedan, consumo diario, para cuántos días alcanza, lo que queda de cada tipo, la merma por conteo y el valor del alimento guardado (este último solo para el productor).
- En **Alimentación** y en el **Panel**, el resumen de la bodega del galpón con el enlace **Ir a la bodega**.
- Si alcanza para menos de 3 días, la alerta **Alimento**: *"Almacén de sacos: alimento para N días…"* (con el nombre de la bodega), una sola por bodega aunque saquen varios galpones.

**Costos del lote** (solo el productor):
1. Pulsa **Registrar gasto**: fecha, tipo de gasto (vacunas y medicamentos, calefacción, cama, luz y agua, **sueldo del operario**, **honorarios del veterinario**, transporte u otros), monto y detalle.
2. El pollito y el alimento se cuentan solos: el alimento, por lo que comió el lote al costo promedio de compra de la bodega.

**Qué aparece:**
- *"Listo · Gasto registrado. El costo del lote se actualizó."*
- **Costo acumulado**, **Costo por kilo vivo hoy** (desde el día 14, con el último pesaje), **A la saca** (costo por kilo proyectado con la predicción) y **Margen estimado**, con un precio de venta que se puede cambiar (viene con el del último cierre).
- **De dónde sale el costo**: pollitos, alimento consumido y cada tipo de gasto, con el total.
- Si falta algo (precio del pollito, costo del alimento o un pesaje), un aviso dice qué falta para que el costo sea completo.
- En el **Panel**, el productor ve el cuadro **Costos del lote** con **Ver y anotar gastos**. El operario y el veterinario no ven costos.

### Paso 17 · Seguimiento técnico del veterinario

**Quién:** Médico veterinario (bioseguridad también el productor). **Dónde:** **Sanidad › Visitas técnicas**, **Sanidad › Laboratorio**, **Sanidad › Libro de medicamentos** y **Bioseguridad** (el productor: **Granja › Bioseguridad**).

| Pantalla | Qué hace | Qué aparece |
|---|---|---|
| **Visitas técnicas** | **Programar visita** o **Registrar informe**: estado del lote, puntuaciones (pododermatitis, marcha, tarso, plumaje), necropsia, condiciones del galpón, hallazgos y recomendaciones. | Al productor le llega la alerta *"Informe de la visita del …"*. Él pulsa **Ver informe**, **Descargar PDF** y **Confirmar lectura**, y el veterinario ve *Leída*. |
| **Laboratorio** | **Registrar envío** de muestras y luego **Registrar resultado**. En serología se pegan los títulos de cada ave. | GMT, CV y % de seropositivas, calculados solos. Si sale **positivo**, alerta de salud al productor. |
| **Bioseguridad** | **Nueva inspección** (17 puntos, cada uno *Sí*, *No* o *No aplica*). | Puntaje en % y lo que falta corregir. |
| **Libro de medicamentos** | **Registrar ingreso** (lote del fabricante, vencimiento, cantidad, registro SENASA) y **Registrar uso** en un tratamiento. | Almacén ordenado por vencimiento, aviso rojo de lotes vencidos o por vencer, y la trazabilidad de qué lote de fármaco se usó en cada tratamiento. |

---

## Etapa D · Fin de la campaña

### Paso 18 · Cerrar el lote (venta)

**Quién:** Productor. **Dónde:** **Lotes → Cerrar lote**.

**Qué hace:**
1. **Venta:** **Fecha de faena** (viene con hoy), **Aves vendidas** (se llena sola), **Peso total vendido (kg)** y **Precio de venta por kg (S/)**.
2. **Costos de la campaña (S/):** **Pollitos**, **Alimento** (lo que comió el lote, al costo de la bodega), **Sanidad** y **Otros** vienen llenos con lo que se anotó en **Costos del lote**, y el **Precio de venta** con el del último cierre. Se pueden corregir.
3. **Datos del camal (opcional):** **Peso de canal (kg)**, **Aves decomisadas** y **Lesiones en patas (%)**.
4. Revisa el **Resultado estimado** y pulsa **Confirmar cierre**.

**Qué le aparece:**
- El **Resultado estimado** antes de confirmar: ingreso, costos, margen y peso promedio por ave.
- *"Listo · Lote cerrado. Margen: S/ …"*. El lote pasa a **Lotes → Cerrados** y el galpón a *Sin limpieza*.
- Si un tratamiento todavía está en carencia, el cierre **se bloquea**: *"La fecha de faena (…) cae dentro de la carencia de …"*. Así no sale a la venta un pollo con residuos de medicamento.
- Otros bloqueos: *"El lote no tiene registros diarios…"*, *"…la fecha de faena no puede ser anterior"* al último registro, o un peso total que da un promedio imposible.

### Paso 19 · Reportes y exportación (en cualquier momento)

**Quién:** Productor y veterinario. **Dónde:** **Lotes → Descargar** en cualquier lote, abierto o cerrado, o **Panel → Descargar** para el lote elegido. El veterinario, que no tiene *Lotes* en su menú, usa el Panel.

**Qué hace:** pulsa **Descargar** y elige el archivo.

**Qué le aparece:**
- **Reporte (PDF y Excel), solo el productor:**
  - Con el lote **cerrado** es el *reporte de cierre*: resumen de la campaña, recepción de pollitos, indicadores, estándar de la línea, mortalidad por edad, bajas por causa, resultado económico y rendimiento de canal (si se llenó). El Excel trae las hojas *Cierre*, *Estándar de la línea*, *Mortalidad por edad*, *Bajas por causa*, *Recepción*, *Registros diarios* (con gráfico), *Sanidad* y *Alertas*.
  - Con el lote **en curso** es el *reporte al día*: los mismos bloques con los datos de hoy (edad, aves vivas, último pesaje, alimento consumido, conversión ajustada, común y de los últimos 7 días), sin la venta ni el resultado económico. En el Excel, la primera hoja se llama *Avance*.
- **Registros diarios (CSV):** un día por fila (fecha, día de vida, mortalidad, sacrificadas, alimento y su tipo, agua, peso, aves pesadas, uniformidad, CV, horas de luz y quién registró). Se abre en Excel con las tildes bien.
- **Informe sanitario (PDF):** carencias, vacunas, tratamientos con su fecha libre para faena y su lote de fármaco, uso de antibióticos con la fórmula, causas de muerte según el veterinario, visitas técnicas y laboratorio.
- **Registro sanitario para SENASA (PDF y Excel):** el documento para presentar a SENASA cuando lo pida. Trae el establecimiento (empresa y RUC, granja con su registro SENASA, ubicación, altitud y galpón), el origen de los pollitos (incubadora, guía, recibidos, descartados y alojados), el vacío sanitario y la limpieza previa del galpón, la mortalidad y el descarte de cada día con el alimento, el agua y la temperatura y humedad, la mortalidad por causa, las vacunas, los tratamientos con el **registro SENASA del producto** y el lote del fármaco, las carencias, el laboratorio, las visitas técnicas, las inspecciones de bioseguridad y los **avisos a SENASA**. Al pie, espacio para las firmas del veterinario y del productor. No lleva costos ni ventas. Si falta el registro de la granja, lo dice arriba.
- **Exportar todo** (botón arriba en **Lotes** y en **Comparativo**): un solo Excel con todos los lotes de la empresa, en las hojas *Lotes* (indicadores de cada uno), *Registros diarios*, *Bajas por causa*, *Revisión de bajas*, *Sanidad* (vacunas y tratamientos) y *Laboratorio*. El del productor agrega en *Lotes* la venta, los costos y el margen de los lotes cerrados; el del veterinario no los trae.
- En **Evidencias** de cada lote: la guía de remisión, los certificados y las fotos ordenadas por sección y fecha.

### Paso 19b · Compras y ventas para SUNAT

**Quién:** Productor. **Dónde:** **Dinero › Compras y ventas (SUNAT)**.

**Qué hace:**
1. La primera vez anota el **RUC de la empresa** (11 dígitos; el sistema revisa el dígito verificador). Sale también en el registro sanitario para SENASA.
2. Elige el **mes**. En **Compras** aparecen solas las compras ya anotadas en AviSmart: los pollitos (precio del pollito al abrir el lote), los ingresos de alimento a la bodega con costo y los gastos del lote. En **Ventas**, la venta de cada lote cerrado.
3. En cada operación pulsa **Anotar comprobante**: tipo (factura, boleta, recibo por honorarios, liquidación de compra o ticket; una venta solo con factura o boleta), serie, número, fecha de emisión, RUC o DNI y razón social del proveedor o cliente, y si la operación está **gravada** (el monto ya incluye el IGV de 18 %), **exonerada** o **inafecta**. Qué operación está exonerada lo confirma con su contador: el sistema no lo supone.
4. Pulsa **Reporte del mes (Excel)**.

**Qué le aparece:**
- Arriba, base imponible, IGV, exonerado o inafecto y lo que está **sin comprobante** en el mes. Cada operación sin comprobante dice *Falta comprobante*.
- El Excel `avismart-sunat-AAAA-MM.xlsx` con las hojas *Resumen* (empresa, RUC, período y totales en soles), *Compras* y *Ventas* (como los registros de compras y ventas: fecha, tipo con su código, serie, número, documento, razón social, base, IGV, exonerado o inafecto y total) y *Sin comprobante*. Es un apoyo para el contador: no emite comprobantes electrónicos ni reemplaza la declaración ante SUNAT.
- Mensajes de validación: *"Factura: falta el RUC del proveedor"*, *"El RUC no es válido…"*, *"Una venta se sustenta con factura o boleta"*, *"Ese comprobante (F001-123) ya está anotado en otra operación"*.

### Paso 20 · Comparar campañas

**Quién:** Productor (y el veterinario, sin costos). **Dónde:** **Lotes › Comparativo** (productor) o **Lote actual › Comparativo** (veterinario).

**Qué hace:** elige el indicador en las pestañas: margen por ave, EPEF, conversión, mortalidad, peso de venta, costo por kg o antibióticos.

**Qué le aparece:**
- El gráfico de todas las campañas, con una nota que dice si conviene un valor mayor o menor. La mejor campaña cerrada lleva la marca *mejor*, y la campaña en curso aparece con barra rayada.
- La tabla **Todas las campañas** y los **promedios por galpón o por línea genética**.
- El veterinario ve los indicadores productivos y sanitarios, pero no los costos ni los márgenes.

### Paso 21 · Limpieza y vacío sanitario

**Quién:** Productor y Operario. **Dónde:** **Bioseguridad → Vacío sanitario** (el productor: **Granja › Bioseguridad**).

**Qué hace:** pulsa **Registrar limpieza** y marca cada paso con su fecha (retiro de cama, lavado, desinfección, cama nueva…) y el desinfectante usado. Se puede completar en varias veces.

**Qué le aparece:** el galpón pasa por *Sin limpieza* → *Limpieza incompleta* → *En vacío* → **Listo**. Queda *Listo* con los 4 pasos obligatorios y 14 días de vacío.

**Desde aquí el ciclo vuelve al Paso 10** con un lote nuevo.

---

## Administración de la plataforma

**Quién:** Plataforma.

| Dónde | Qué hace | Qué aparece |
|---|---|---|
| **Clientes** | Ve todos los clientes. | Totales de clientes activos, cuentas activas, lotes activos y suspendidos. |
| **Ficha del cliente → Suspender / Reactivar cliente** | Corta o devuelve el acceso de toda la empresa. | Mientras está suspendido, sus cuentas ven *"El acceso de tu empresa está suspendido. Comunícate con AviSmart"*. |
| **Ficha del cliente → Entrar como soporte** | Trabaja dentro del cliente con los permisos de su productor, hasta 4 horas. | La franja amarilla *"Modo soporte en … lo que hagas queda registrado a tu nombre"*, y abajo **"Soporte AviSmart"**. Con **Salir del modo soporte** vuelve a la plataforma. |
| **Ficha del cliente → Eliminar** (solo si está suspendido) | Pide escribir el nombre del cliente y pulsar **Eliminar para siempre**. | Se descarga un archivo `.json` con toda su información (sin claves) y la solicitud pasa a *Descartadas* como **"Cliente dado de baja"**. |
| **Uso del sistema** | Revisa qué clientes usan AviSmart a diario (7, 30 o 90 días). | Estado de cada cliente: **Al día**, **Irregular**, **Sin uso**, **Sin lote** o **Inactivo**, más un gráfico de registros recibidos. No muestra datos productivos. |
| **Cuentas de plataforma** | Crea cuentas del equipo AviSmart y revisa Telegram y las copias de seguridad. | **Notificaciones por Telegram:** el bot, el chat al que llegan los avisos y **Enviar mensaje de prueba**. **Copias de seguridad:** la última copia, el espacio libre y **Crear copia ahora**. |

---

## Resumen del flujo

| # | Etapa | Quién | Dónde |
|---|---|---|---|
| 1 | Solicitud | Interesado | Web → Contacto |
| 2 | Confirmar correo | Interesado | Su correo |
| 3 | Revisar solicitud | Plataforma | Solicitudes |
| 4 | Crear el cliente | Plataforma | Convertir en cliente |
| 5 | Primer ingreso | Productor | Login → Cambiar clave → Hoy (Primeros pasos) |
| 6 | Granja y galpones | Productor | Granja › Granjas y galpones |
| 7 | Cuentas del equipo | Productor | Menú del usuario → Personal y ajustes |
| 8 | Avisos por correo y Telegram | Todos / Productor | Menú del usuario → Notificaciones |
| 9 | Planes sanitarios | Veterinario | Sanidad › Protocolos; menú del usuario → Parámetros y cuenta |
| 10 | Abrir el lote | Productor | Lotes → Abrir lote |
| 11 | Registro del día | Operario | Hoy → Registrar ahora, o Registro del día (productor: Lote actual › Registro del día) |
| 11b | Tareas del día y fechas | Productor / Operario | Hoy y Calendario |
| 12 | Seguimiento | Productor | Lote actual › Panel del lote |
| 13 | Alertas | Productor / Veterinario | Alertas |
| 13b | Enviar las bajas | Operario / Productor | Sanidad › Revisión de bajas |
| 14 | Revisión de bajas | Veterinario | Mi bandeja, o Sanidad › Revisión de bajas |
| 15 | Vacunas y tratamientos | Veterinario y Operario | Sanidad › Vacunas y tratamientos |
| 16 | Alimentación | Veterinario / Productor / Operario | Alimento › Plan de alimento y Bodega; Dinero › Costos del lote |
| 17 | Seguimiento técnico | Veterinario | Sanidad › Visitas técnicas, Laboratorio y Libro de medicamentos; Bioseguridad |
| 18 | Cerrar el lote | Productor | Lotes → Cerrar lote |
| 19 | Reportes y exportación | Productor / Veterinario | Lotes → Descargar, o Panel → Descargar |
| 19b | Compras y ventas SUNAT | Productor | Dinero › Compras y ventas (SUNAT) |
| 20 | Comparar campañas | Productor / Veterinario | Lotes › Comparativo, o Lote actual › Comparativo |
| 21 | Vacío sanitario | Productor / Operario | Granja › Bioseguridad (operario: Bioseguridad) → vuelve al paso 10 |

El detalle con los datos de la demostración y lo que se debe ver en cada prueba está en [FLUJO_DE_PRUEBA.md](FLUJO_DE_PRUEBA.md).
