"""Genera un panel de revisión de EJEMPLO sin usar la API (datos inventados).

    python demo.py
"""
import webbrowser
from pathlib import Path

import motor


def op(**k):
    base = dict(stock_confirmado=True, coincidencia="exacta", precio_verificado=True, emite_factura=True,
                entrega="despacho_copiapo", dias_entrega=4, costo_envio=0)
    return {**base, **k}


ITEMS = [
    {"descripcion": "Casco de seguridad clase B con barbiquejo, blanco", "cantidad": 20, "unidad": "unidad",
     "comentario": "Retiro inmediato en Copiapó, stock confirmado.",
     "opciones": [op(proveedor="construmart", producto="Casco de seguridad blanco con barbiquejo", marca_modelo="Clase B",
                     url="https://www.construmart.cl/ejemplo-casco", precio_unitario=8990, entrega="retiro_tienda_copiapo", dias_entrega=1),
                  op(proveedor="sodimac", producto="Casco de seguridad blanco", url="https://www.sodimac.cl/ejemplo-casco",
                     precio_unitario=7990, costo_envio=5990, dias_entrega=5, coincidencia="equivalente")]},
    {"descripcion": "Guante de cabritilla para soldador", "cantidad": 50, "unidad": "par",
     "opciones": [op(proveedor="easy", producto="Guante cabritilla soldador", url="https://www.easy.cl/ejemplo-guante",
                     precio_unitario=3490, costo_envio=4990, stock_confirmado=False, dias_entrega=6)]},
    {"descripcion": "Extintor PQS 10 kg certificado", "cantidad": 6, "unidad": "unidad",
     "opciones": [op(proveedor="mercadolibre", producto="Extintor PQS 10 kg certificado", url="https://articulo.mercadolibre.cl/ejemplo-extintor",
                     precio_unitario=32990, costo_envio=0, dias_entrega=3,
                     vendedor_ml={"nombre": "Vendedor ejemplo", "tipo": "platinum", "pct_positivas": 98, "ventas": 2300, "compra_protegida": True}),
                  op(proveedor="mercadolibre", producto="Extintor 10 kg", url="https://articulo.mercadolibre.cl/ejemplo-extintor-2",
                     precio_unitario=24990, precio_verificado=False, dias_entrega=10,
                     vendedor_ml={"nombre": "Vendedor nuevo", "tipo": "otro", "pct_positivas": 88, "ventas": 12, "compra_protegida": True})]},
    {"descripcion": "Esmeril angular 7\" 2200W", "cantidad": 3, "unidad": "unidad",
     "opciones": [op(proveedor="sodimac", producto="Esmeril angular 7\" 2200W", marca_modelo="Marca ejemplo", url="https://www.sodimac.cl/ejemplo-esmeril",
                     precio_unitario=69990, costo_envio=7990, dias_entrega=5)]},
]
ITEMS.append({"descripcion": "Neumático 295/80R22.5 tracción para camión", "cantidad": 8, "unidad": "unidad",
              "comentario": "Salfa es especialista en neumáticos; no publica precio, pedir cotización.",
              "opciones": [op(proveedor="salfa", producto="Neumático 295/80R22.5 tracción", marca_modelo="Marca ejemplo",
                              url="https://www.salfa.cl/ejemplo-neumatico", precio_unitario=None, precio_verificado=False,
                              entrega="retiro_tienda_copiapo", dias_entrega=3)]})
SIN = [{"descripcion": "Cinta de demarcación \"PELIGRO\" 500 m", "cantidad": 10,
        "motivo": "Solo se encontraron rollos de 100 m; consultar si el cliente acepta 50 rollos de 100 m."}]

cfg = motor.cargar_config()
prop = motor.armar_propuesta(cfg, {"cliente": "Minera Ejemplo SpA (EJEMPLO)", "referencia": "RFQ-2026-0412",
                                   "lugar_entrega": "Bodega Copiapó", "plazo_dias": 7},
                             ITEMS, SIN, "EJEMPLO con datos inventados. 5 de 6 ítems con oferta. Neumáticos: falta el precio de Salfa. "
                             "Guantes: stock sin confirmar. Extintor: se descartó un vendedor sin reputación. "
                             "Cinta: no hay rollo de 500 m.")
rutas = motor.guardar_propuesta(prop)
print("Control de misión:", rutas["mision"])
print("Panel clásico:", rutas["panel"])
print("Totales sugeridos:", prop["totales_sugeridos"])
webbrowser.open(Path(rutas["mision"]).as_uri())
