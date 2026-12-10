# Cotizador agente — productos para la minería (CLP)

Dos formas de cotizar con el mismo catálogo (`catalogo.json`):

1. **Agente IA** (`agente.py`): conversa con el cliente, busca productos, pregunta lo que falta
   (cantidades, región, faena remota), calcula y guarda la cotización formal.
2. **Página web** (`web/index.html`): calculadora instantánea, sin IA ni costos de API.

Los montos **siempre** los calcula `motor.py` (o el mismo cálculo en la web), nunca el modelo:
descuentos por volumen, despacho por región (+25% faena remota, gratis sobre $5.000.000 neto),
IVA 19% y redondeo a peso.

## Catálogo

`catalogo.json` trae **precios de ejemplo**. Edita productos, precios, descuentos, regiones,
validez y nombre de empresa. Después de cambiarlo:

```bash
python actualizar_web.py   # copia el catálogo dentro de la página web
```

El agente lee `catalogo.json` en cada consulta, no hay que reconfigurarlo.

## Agente IA

Usa **Claude Managed Agents** (beta): Anthropic ejecuta el bucle del agente; las herramientas
(`buscar_productos`, `calcular_cotizacion`, `guardar_cotizacion`) se ejecutan en tu equipo.
Se cobra el tiempo de sesión además de los tokens, y el historial de sesiones queda guardado
hasta que lo borres.

```bash
pip install anthropic
ant auth login            # o define ANTHROPIC_API_KEY
python configurar_agente.py   # una sola vez (o al cambiar instrucciones/herramientas)
python agente.py
```

Ejemplo:

```
Tú: Necesito 60 cascos, 25 lámparas y polines de carga para una faena en Antofagasta
```

Las cotizaciones confirmadas se guardan en `cotizaciones/COT-AAAAMMDD-HHMMSS.md` y `.json`.

Las instrucciones del agente están en `SISTEMA` dentro de `configurar_agente.py`.
