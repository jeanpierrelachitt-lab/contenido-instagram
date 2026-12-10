"""Herramientas propias del agente: definiciones y ejecución local."""

import json

import motor

_ITEMS = {
    "type": "array",
    "description": "Productos a cotizar",
    "items": {
        "type": "object",
        "properties": {
            "sku": {"type": "string", "description": "SKU exacto del catálogo, p. ej. EPP-001"},
            "cantidad": {"type": "number", "description": "Cantidad en la unidad del producto"},
        },
        "required": ["sku", "cantidad"],
    },
}
_REGION = {"type": "string", "description": "Región de Chile de despacho, p. ej. Antofagasta"}
_REMOTA = {"type": "boolean", "description": "true si la entrega es en faena remota (recargo de despacho)"}

HERRAMIENTAS = [
    {
        "type": "custom",
        "name": "buscar_productos",
        "description": "Busca en el catálogo por palabras clave y/o categoría. Devuelve SKU, nombre, "
                       "unidad, precio neto en CLP, plazo y descuentos por volumen. Con consulta vacía "
                       "devuelve todo el catálogo y las regiones de despacho.",
        "input_schema": {
            "type": "object",
            "properties": {
                "consulta": {"type": "string", "description": "Palabras clave, p. ej. 'casco' o 'correa 36'"},
                "categoria": {"type": "string", "description": "Opcional: EPP, Perforación, Molienda, "
                              "Transporte de material, Hidráulica y lubricación"},
            },
        },
    },
    {
        "type": "custom",
        "name": "calcular_cotizacion",
        "description": "Calcula la cotización: descuentos por volumen, despacho, IVA y total en CLP.",
        "input_schema": {
            "type": "object",
            "properties": {"items": _ITEMS, "region": _REGION, "faena_remota": _REMOTA},
            "required": ["items", "region"],
        },
    },
    {
        "type": "custom",
        "name": "guardar_cotizacion",
        "description": "Genera y guarda la cotización formal con número. Úsala solo cuando el cliente "
                       "la confirme y haya entregado sus datos.",
        "input_schema": {
            "type": "object",
            "properties": {
                "cliente": {
                    "type": "object",
                    "properties": {
                        "empresa": {"type": "string"},
                        "rut": {"type": "string"},
                        "contacto": {"type": "string"},
                        "email": {"type": "string"},
                    },
                    "required": ["empresa", "contacto"],
                },
                "items": _ITEMS,
                "region": _REGION,
                "faena_remota": _REMOTA,
                "observaciones": {"type": "string"},
            },
            "required": ["cliente", "items", "region"],
        },
    },
]


def ejecutar(nombre: str, entrada: dict) -> tuple[str, bool]:
    """Devuelve (texto_resultado, es_error)."""
    cat = motor.cargar_catalogo()
    try:
        if nombre == "buscar_productos":
            res = motor.buscar_productos(cat, entrada.get("consulta", ""), entrada.get("categoria", ""))
            salida = {"productos": res}
            if not entrada.get("consulta") and not entrada.get("categoria"):
                salida["regiones_despacho"] = list(cat["despacho"]["regiones"])
            return json.dumps(salida, ensure_ascii=False), False
        if nombre == "calcular_cotizacion":
            res = motor.calcular_cotizacion(cat, entrada["items"], entrada["region"],
                                            bool(entrada.get("faena_remota", False)))
            return json.dumps(res, ensure_ascii=False), False
        if nombre == "guardar_cotizacion":
            res = motor.guardar_cotizacion(cat, entrada["cliente"], entrada["items"], entrada["region"],
                                           bool(entrada.get("faena_remota", False)),
                                           entrada.get("observaciones", ""))
            return json.dumps(res, ensure_ascii=False), False
        return f"Herramienta desconocida: {nombre}", True
    except (ValueError, KeyError, TypeError) as e:
        return f"Error: {e}", True
