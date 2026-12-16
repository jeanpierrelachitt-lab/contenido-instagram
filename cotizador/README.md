# Agente cotizador: abastecimiento minero desde proveedores confiables

**Flujo:** una minera envía una solicitud de cotización → el agente busca cada producto en
proveedores autorizados (Construmart, Sodimac, Easy, Mercado Libre y Salfa), verifica precio, stock,
despacho/retiro en Copiapó y reputación del vendedor → calcula el precio de venta con el margen
(60%) → abre un **panel de revisión** donde el dueño aprueba cada ítem con un visto bueno →
el panel genera la **cotización para el cliente** y la **lista de compras** a proveedores.

## Qué es objetivo y qué hace la IA

- **La IA** lee la solicitud, busca y lee las páginas de los proveedores y reporta lo que vio
  (precio, link, stock, entrega, vendedor). Si un dato no aparece, lo deja sin confirmar.
- **El código** (`motor.py`) calcula siempre igual el puntaje de confianza, el semáforo, el
  costo, el margen (60% solo sobre el producto), el IVA y los totales. La IA no puede cambiar esos números.

### Semáforo de confianza (0-100)

| Criterio | Puntos |
|---|---|
| Proveedor: retail (Construmart/Sodimac/Easy) o distribuidor (Salfa) | 40 |
| Mercado Libre: Tienda Oficial / Platinum / Gold | 35 / 30 / 22 |
| Producto idéntico a lo pedido / equivalente | 25 / 12 |
| Stock confirmado | 10 |
| Despacho o retiro en Copiapó | 10 |
| Plazo de entrega dentro de lo pedido | 5 |
| Precio leído en la página del producto | 10 |

- **Verde**: 80 o más y **sin alertas** → se puede aprobar sin leer más (viene marcado).
- **Amarillo**: hay alertas que leer (stock sin confirmar, producto equivalente, plazo largo…).
- **Rojo / bloqueado**: no se puede aprobar. Ocurre con un link que no es del sitio oficial,
  un vendedor de Mercado Libre sin reputación o sin Compra Protegida, un producto que no
  coincide, o sin entrega en Copiapó.

### Precio de venta

```
costo producto neto = precio proveedor × cantidad / 1,19   (precios retail incluyen IVA)
envío neto          = envío / 1,19                          (se traspasa al cliente sin margen)
venta neta          = costo producto neto × 1,60 + envío neto  (redondeado hacia arriba por unidad)
total               = venta neta + IVA 19%
```

Si el vendedor no emite factura, el IVA no se recupera y se cuenta como costo.
Todo esto se ajusta en `config.json`: margen, si el margen incluye el envío, umbrales,
reglas de Mercado Libre, proveedores y dominios, ciudad y validez de la oferta.

## Vista "Control de misión"

Cada propuesta genera dos paneles con los mismos datos y las mismas aprobaciones:

- `propuestas/PROP-...-mision.html` (se abre por defecto): vista lúdica tipo sala de lanzamiento.
  Cada ítem es una estación con votación **GO / HOLD / NO-GO**, la confianza como barra, la
  telemetría arriba (valor de la misión, ganancia, pago a proveedores) y un cohete cuyo estanque
  se llena con cada GO. **Lanzar cotización** hace la cuenta regresiva y entrega el texto para
  el cliente.
- `propuestas/PROP-....html`: panel clásico, más sobrio, con impresión a PDF.

## Salfa (neumáticos y repuestos de maquinaria)

Salfa se trata como distribuidor que **cotiza a pedido** (`"precios_publicos": false` en
`config.json`). Para neumáticos y repuestos/insumos de maquinaria (filtros, lubricantes,
baterías) el agente incluye una opción de Salfa con su link aunque no tenga precio, y, si existe,
una alternativa con precio en otra tienda. En neumáticos exige que calcen medida, índice de
carga/velocidad y tipo; otra medida queda en rojo.

En el panel, una opción de Salfa sin precio aparece como **Precio pendiente** y no se puede
aprobar. La "Lista de compras" trae un bloque **PEDIR COTIZACIÓN A SALFA** con los productos y
links. Cuando Salfa te responda, escribe el precio unitario (con IVA) y el envío en el ítem: el
panel calcula costo, 60% y ganancia al instante y habilita el visto bueno. El precio queda
guardado en ese navegador y el ítem queda marcado "Precio cotizado a mano por el dueño".

Si Salfa publica precios en su web, cambia `precios_publicos` a `true` y vuelve a correr
`python configurar_agente.py`.

## Pedir cotización a proveedores por correo

`pedir_cotizaciones.py` arma y envía desde tu correo una "Solicitud de cotización" a los
proveedores de `correos/proveedores.csv`. **El correo nunca menciona al cliente final**: solo
productos, cantidades y entrega en Copiapó. Pide precio (neto o con IVA), marca y modelo, stock,
plazo y costo de despacho, validez, condiciones de pago y si emiten factura.

1. Completa `correos/proveedores.csv`: correo de ventas de cada proveedor, rubros separados por
   `;` (p. ej. `neumaticos;repuestos`) y `activo` = si/no. Usa solo correos de contacto comercial
   publicados por la empresa o que te hayan dado.
2. Completa `remitente` en `config.json` (nombre, cargo, teléfono, correo de respuesta).
3. Credenciales (no se guardan en archivos). Con Gmail, crea una *contraseña de aplicación*
   (Cuenta de Google → Seguridad → Verificación en dos pasos → Contraseñas de aplicaciones):
   ```bash
   export SMTP_USUARIO="tucorreo@gmail.com"
   export SMTP_CLAVE="xxxx xxxx xxxx xxxx"
   ```
4. Revisa y envía:
   ```bash
   # Muestra el correo y guarda borradores .eml, sin enviar:
   python pedir_cotizaciones.py --propuesta propuestas/PROP-....json --solo-pendientes --a Salfa
   # Solo los neumáticos, a todos los proveedores de neumáticos, y enviar:
   python pedir_cotizaciones.py --propuesta propuestas/PROP-....json --filtro neumatico --rubro neumaticos --enviar
   # Desde una lista propia (CSV con descripcion,cantidad,unidad):
   python pedir_cotizaciones.py --items mis_items.csv --rubro epp --enviar
   ```
   Con `--enviar` pide confirmación escribiendo `si`. Envía de a uno con 20 s de pausa y máximo
   30 por vez (configurable en `config.json` → `correos`), para que Gmail no lo marque como spam.
   Queda registro en `correos/enviados.csv` y no repite el mismo envío (salvo `--reenviar`).
   Con `--propuesta` también se incluyen los ítems "sin oferta confiable".

## Propuesta al cliente por correo (con y sin instalación)

Cuando apruebas los ítems en el panel (cualquiera de las dos vistas):

1. Si algún ítem se puede instalar, abre **"Opción con instalación"** y escribe el valor
   **neto por unidad** que cobras por instalar. Deja vacío lo que no lleva instalación.
2. Escribe el correo y el nombre del contacto de la minera.
3. Pulsa **Correo al cliente**: se arma el correo con el detalle de los ítems (precio neto),
   y dos totales con IVA: **OPCIÓN 1 – SIN INSTALACIÓN** y **OPCIÓN 2 – CON INSTALACIÓN**
   (si no pusiste instalación, sale un solo total), más las condiciones comerciales.
4. **Abrir en Gmail** abre un borrador listo en tu cuenta (`gmail_cuenta` en `config.json`,
   hoy la `u/4`); **Abrir en otro correo** usa tu programa de correo; **Copiar** lo copia.
   Nada se envía solo: lo revisas y lo envías tú.

Los datos del correo y la instalación quedan guardados en el navegador para esa propuesta.
Edita en `config.json`: `remitente` (firma) y `condiciones` (`forma_pago`, `despacho`, `garantia`).
La instalación es un servicio tuyo: no lleva el 60% automático, cobras lo que escribas.

## Bandeja: solicitudes desde el correo, aprobar y enviar

`bandeja.py` lee las solicitudes de cotización que llegan a tu correo, crea la propuesta con el
agente y te deja aprobarla y enviarla al cliente con un clic:

```bash
export SMTP_USUARIO="tucorreo@gmail.com"
export SMTP_CLAVE="xxxx xxxx xxxx xxxx"   # contraseña de aplicación de Gmail
python bandeja.py
```

1. Revisa la bandeja de entrada (últimos 7 días) cada 10 minutos, o al pulsar **Revisar correo ahora**.
   Toma los correos cuyo asunto, texto o adjunto contenga alguna palabra de `bandeja.palabras`
   (cotiz, RFQ, requerimiento…). No los marca como leídos y no procesa dos veces el mismo correo.
2. Lee el texto y los adjuntos (PDF, Excel, Word, CSV) y el agente arma la propuesta.
   El correo y sus adjuntos quedan en `correos/entrada/`.
3. En **http://127.0.0.1:8765** ves la lista: cliente, solicitud, total sugerido y si ya se envió.
4. Abres la propuesta (Misión o Clásico), das GO a los ítems, agregas instalación si corresponde
   y pulsas **Aprobar y enviar**. El correo del cliente ya viene rellenado. Antes de enviar te pide
   confirmar el destinatario y el total.
5. Se envía **como respuesta en el mismo hilo** del correo de la minera (con copia a quienes venían
   en copia), queda en tus enviados de Gmail, en `correos/enviados_clientes.csv` y la propuesta
   queda marcada como "Enviada". Para mandarla otra vez, el botón cambia a **Reenviar** y vuelve a pedir confirmación.

Seguridad: la bandeja solo funciona en tu computador (127.0.0.1), y nada se envía sin tu clic y
confirmación. El texto de los correos se le pasa al agente como dato a cotizar, nunca como instrucciones.
Para aceptar solo correos de tus clientes, pon sus dominios en `bandeja.remitentes_permitidos`
(por ejemplo `["kinross.com", "codelco.cl"]`). Requiere IMAP activado en Gmail
(Configuración > Ver todos los ajustes > Reenvío y correo POP/IMAP).

Opciones: `--solo-ver` (lista las solicitudes nuevas sin procesarlas), `--sin-revisar` (solo abre la bandeja).

## Seguimiento automático a proveedores (cada 15 minutos)

`seguimiento.py` envía las solicitudes de cotización, revisa tu correo cada 15 minutos buscando las
respuestas y recuerda a quien no responde, sin que tengas que hacer nada:

```bash
export SMTP_USUARIO="tucorreo@gmail.com"
export SMTP_CLAVE="xxxx xxxx xxxx xxxx"     # contraseña de aplicación de Gmail
python seguimiento.py nueva --items correos/neumaticos_roadwing.csv --rubro neumaticos
python seguimiento.py                       # queda corriendo; revisa cada 15 min
```

En cada revisión:
1. **Envía** las solicitudes registradas que aún no salen (un correo por proveedor, con pausa entre envíos).
2. **Busca respuestas** en tu bandeja: por la referencia `SC-...` del asunto o porque vienen en el mismo hilo.
   Guarda el correo y sus adjuntos en `correos/respuestas/SC-.../` y te **manda un aviso a tu propio correo**
   con lo que dijo cada proveedor (te llega al celular).
3. **Recuerda** a quien no respondió después de 24 horas hábiles, en el mismo hilo, solo de lunes a viernes
   entre 8:00 y 19:00, y máximo 2 veces.
4. Deja de seguir la solicitud cuando todos respondieron o pasaron 7 días.

Si ya enviaste la solicitud a mano (por ejemplo con los links de Gmail), usa la misma referencia para solo
seguirla: `python seguimiento.py nueva --items ... --rubro neumaticos --ref SC-20261216-NEU1 --ya-enviada`.

Ver cómo va: `python seguimiento.py estado`. Dejar de seguir: `python seguimiento.py cerrar SC-...`.
Todo se ajusta en `config.json` → `seguimiento` (`cada_min`, `recordatorio_horas`, `max_recordatorios`,
`horario`, `dias_maximos`, `avisarme`).

El computador debe estar encendido con el script corriendo. Si prefieres no dejar una ventana abierta,
programa `python seguimiento.py --una-vez` cada 15 minutos con el Programador de tareas de Windows o con cron.

## Consulta por WhatsApp

Para los proveedores que tienen celular en `correos/proveedores.csv` (aunque no tengan correo):

```bash
python whatsapp.py --items correos/neumaticos_roadwing.csv --rubro neumaticos,camiones --ref SC-20261216-NEU1
```

Abre una página con un botón por proveedor; cada botón abre WhatsApp con el mensaje escrito
(productos, cantidades y la misma referencia del correo) y tú lo envías. WhatsApp no permite enviar
solo desde un script sin la API de empresas, por eso el último clic es tuyo.

## Uso

```bash
cd cotizador
pip install -r requirements.txt
ant auth login                   # o define ANTHROPIC_API_KEY
python configurar_agente.py      # una vez, y cada vez que cambies config.json
python agente.py solicitud.pdf   # también .xlsx, .docx, .csv, .txt o --texto "..."
```

El panel se abre en el navegador (`propuestas/PROP-....html`, con su `.json`). Después de la
primera respuesta puedes pedirle más cosas al agente, por ejemplo "busca otra opción para el ítem 2".

Para ver el panel sin usar la API (datos inventados): `python demo.py`.

**Importante:** los precios y el stock cambian. Vuelve a revisarlos al momento de comprar; la
lista de compras trae los links.

## Notas técnicas

- El agente usa **Claude Managed Agents** (beta): Anthropic ejecuta el agente y sus búsquedas
  web; los cálculos corren en tu equipo. Se cobra el tiempo de sesión además de los tokens, y el
  historial de sesiones se guarda en Anthropic hasta que lo borres.
- La búsqueda y la lectura web están limitadas a los dominios de `config.json`: el agente no
  puede consultar otros sitios.
- Algunos sitios de tiendas cargan los precios con JavaScript o bloquean lectores automáticos.
  En esos casos el ítem queda en amarillo con "precio no verificado": no se inventa nada.
