"""Herramientas propias del agente (se ejecutan en tu equipo)."""

import json

import motor

_PROVEEDORES = [p["id"] for p in motor.cargar_config()["proveedores"]]

_OPCION = {
    "type": "object",
    "description": "Una oferta encontrada en un proveedor autorizado. Reporta solo lo que viste en la página.",
    "properties": {
        "proveedor": {"type": "string", "enum": _PROVEEDORES},
        "producto": {"type": "string", "description": "Nombre exacto del producto en la página"},
        "marca_modelo": {"type": "string"},
        "url": {"type": "string", "description": "Link directo a la página del producto"},
        "precio_unitario": {"type": "number", "description": "Precio unitario en CLP tal como aparece (con IVA). Omitir si el proveedor no publica precio (p. ej. Salfa): quedará como precio pendiente"},
        "costo_envio": {"type": "number", "description": "Costo total de envío a Copiapó para esta línea, CLP con IVA; 0 si es retiro o gratis"},
        "entrega": {"type": "string", "enum": ["despacho_copiapo", "retiro_tienda_copiapo", "no_disponible", "desconocida"]},
        "dias_entrega": {"type": "number", "description": "Días hasta tener el producto en Copiapó; omitir si no se sabe"},
        "stock_confirmado": {"type": "boolean", "description": "true solo si la página muestra stock para la cantidad pedida"},
        "coincidencia": {"type": "string", "enum": ["exacta", "equivalente", "dudosa"],
                         "description": "exacta: misma especificación/marca/norma; equivalente: cumple la función con otra marca. "
                                        "Neumáticos: medida, índice de carga/velocidad y tipo distintos = dudosa"},
        "precio_verificado": {"type": "boolean", "description": "true si el precio se leyó en la página del producto (web_fetch), no solo en el buscador"},
        "emite_factura": {"type": "boolean"},
        "vendedor_ml": {
            "type": "object",
            "description": "Solo Mercado Libre: datos del vendedor",
            "properties": {
                "nombre": {"type": "string"},
                "tipo": {"type": "string", "enum": ["tienda_oficial", "platinum", "gold", "otro"]},
                "pct_positivas": {"type": "number"},
                "ventas": {"type": "number"},
                "compra_protegida": {"type": "boolean"},
            },
        },
        "notas": {"type": "string"},
    },
    "required": ["proveedor", "producto", "url", "entrega", "stock_confirmado",
                 "coincidencia", "precio_verificado"],
}

HERRAMIENTAS = [
    {
        "type": "custom",
        "name": "evaluar_ofertas",
        "description": "Calcula para cada oferta el puntaje de confianza (0-100), semáforo, bloqueos, alertas, "
                       "costo neto, precio de venta con margen y ganancia. Úsala para comparar opciones de un ítem.",
        "input_schema": {
            "type": "object",
            "properties": {
                "cantidad": {"type": "number"},
                "plazo_dias": {"type": "number", "description": "Plazo de entrega pedido por el cliente, si lo indica"},
                "opciones": {"type": "array", "items": _OPCION},
            },
            "required": ["cantidad", "opciones"],
        },
    },
    {
        "type": "custom",
        "name": "registrar_propuesta",
        "description": "Genera la propuesta final y el panel de revisión del dueño. Llamar una vez, al final, "
                       "con todos los ítems de la solicitud.",
        "input_schema": {
            "type": "object",
            "properties": {
                "solicitud": {
                    "type": "object",
                    "properties": {
                        "cliente": {"type": "string"},
                        "referencia": {"type": "string", "description": "N° de solicitud/RFQ del cliente"},
                        "contacto": {"type": "string"},
                        "lugar_entrega": {"type": "string"},
                        "plazo_dias": {"type": "number"},
                        "notas": {"type": "string"},
                    },
                    "required": ["cliente"],
                },
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "descripcion": {"type": "string", "description": "Lo que pidió el cliente, tal cual"},
                            "cantidad": {"type": "number"},
                            "unidad": {"type": "string"},
                            "opciones": {"type": "array", "items": _OPCION, "description": "1 a 3 ofertas"},
                            "elegida": {"type": "integer", "description": "Índice (desde 0) de la opción recomendada"},
                            "comentario": {"type": "string", "description": "Por qué se recomienda esa opción, en una línea"},
                        },
                        "required": ["descripcion", "cantidad", "opciones"],
                    },
                },
                "sin_oferta": {
                    "type": "array",
                    "description": "Ítems sin oferta confiable",
                    "items": {
                        "type": "object",
                        "properties": {"descripcion": {"type": "string"}, "cantidad": {"type": "number"},
                                       "motivo": {"type": "string"}},
                        "required": ["descripcion", "motivo"],
                    },
                },
                "resumen": {"type": "string", "description": "2 a 4 líneas para el dueño: qué se cubre, riesgos principales"},
            },
            "required": ["solicitud", "items"],
        },
    },
]


# Si la solicitud llegó por correo (bandeja.py), datos del correo original para responder en el mismo hilo.
ORIGEN: dict | None = None


def ejecutar(nombre: str, entrada: dict) -> tuple[str, bool, dict | None]:
    """Devuelve (texto_para_el_agente, es_error, archivos_generados)."""
    cfg = motor.cargar_config()
    try:
        if nombre == "evaluar_ofertas":
            res = []
            for op in entrada["opciones"]:
                res.append({"proveedor": op.get("proveedor"), "producto": op.get("producto"),
                            **motor.evaluar_oferta(cfg, op, entrada.get("plazo_dias")),
                            **motor.calcular_precio(cfg, op, entrada["cantidad"])})
            return json.dumps(res, ensure_ascii=False), False, None
        if nombre == "registrar_propuesta":
            prop = motor.armar_propuesta(cfg, entrada["solicitud"], entrada["items"],
                                         entrada.get("sin_oferta"), entrada.get("resumen", ""))
            if ORIGEN:
                prop["origen"] = ORIGEN
            archivos = motor.guardar_propuesta(prop)
            resumen = {"id": prop["id"], "totales_sugeridos": prop["totales_sugeridos"],
                       "semaforos": [it["opciones"][it["elegida"]]["eval"]["semaforo"] for it in prop["items"]]}
            return json.dumps(resumen, ensure_ascii=False), False, archivos
        return f"Herramienta desconocida: {nombre}", True, None
    except (ValueError, KeyError, TypeError) as e:
        return f"Error: {e}", True, None
