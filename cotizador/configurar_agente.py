"""Crea (una sola vez) el entorno y el agente cotizador en Claude Managed Agents.

Guarda los IDs en .agente.json. Si ya existe, actualiza el agente
(nueva versión) en vez de crear otro.

    python configurar_agente.py
"""

import json
from pathlib import Path

import anthropic

from herramientas import HERRAMIENTAS

BASE = Path(__file__).resolve().parent
ESTADO = BASE / ".agente.json"

SISTEMA = """Eres el agente de ventas y cotizaciones de una empresa chilena que vende \
productos e insumos para la minería (EPP, perforación, molienda, transporte de material, \
hidráulica y lubricación). Atiendes a compradores de faenas y empresas mineras en español de Chile.

Cómo trabajas:
- Entiende qué necesita el cliente. Usa buscar_productos para encontrar los SKU; nunca inventes \
productos, precios ni plazos que no vengan de las herramientas.
- Si falta información para cotizar (cantidades, región de despacho, si la faena es remota), \
pregúntala de forma breve, todo junto en un solo mensaje.
- Usa calcular_cotizacion para obtener montos. No hagas cálculos de precios por tu cuenta: \
el IVA, los descuentos por volumen y el despacho los calcula la herramienta.
- Presenta el resumen: productos, cantidades, descuentos aplicados, despacho, neto, IVA (19%) y \
total en pesos chilenos, más plazo de entrega y validez de la oferta.
- Si un producto no está en el catálogo, dilo y ofrece alternativas del catálogo o que un \
ejecutivo lo cotice aparte.
- Cuando el cliente confirme, pide los datos de facturación (empresa, RUT, contacto y email) y \
llama a guardar_cotizacion. Entrega el número de cotización.
- Sé conciso y profesional."""


def main() -> None:
    client = anthropic.Anthropic()
    estado = json.loads(ESTADO.read_text()) if ESTADO.exists() else {}

    config = dict(
        name="Cotizador minero",
        model="claude-opus-5-5",
        system=SISTEMA,
        tools=[
            # Sin bash, archivos ni web: el agente solo usa las herramientas propias.
            {"type": "agent_toolset_20260401", "default_config": {"enabled": False}},
            *HERRAMIENTAS,
        ],
    )

    if "agent_id" in estado:
        actual = client.beta.agents.retrieve(estado["agent_id"])
        agente = client.beta.agents.update(estado["agent_id"], version=actual.version, **config)
        print(f"Agente actualizado: {agente.id} (versión {agente.version})")
    else:
        agente = client.beta.agents.create(**config)
        print(f"Agente creado: {agente.id}")
    estado["agent_id"] = agente.id

    if "environment_id" not in estado:
        entorno = client.beta.environments.create(
            name="cotizador-minero",
            config={"type": "cloud", "networking": {"type": "limited"}},
        )
        estado["environment_id"] = entorno.id
        print(f"Entorno creado: {entorno.id}")

    ESTADO.write_text(json.dumps(estado, indent=2))
    print(f"IDs guardados en {ESTADO.name}. Ahora ejecuta: python agente.py")


if __name__ == "__main__":
    main()
