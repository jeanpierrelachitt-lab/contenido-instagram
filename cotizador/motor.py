"""Motor determinista: confianza del proveedor, precio de venta y propuesta para revisión.

El agente IA solo aporta datos que encontró (precio, link, stock, despacho...).
Los puntajes, el margen, el IVA y los totales se calculan aquí, siempre igual,
para que la revisión del dueño sea objetiva.
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

BASE = Path(__file__).resolve().parent
CONFIG_PATH = BASE / "config.json"
PLANTILLA = BASE / "plantilla_panel.html"
PLANTILLA_MISION = BASE / "plantilla_mision.html"  # vista lúdica "control de misión"
SALIDA = BASE / "propuestas"

ENTREGAS_OK = {"despacho_copiapo": "Despacho a Copiapó", "retiro_tienda_copiapo": "Retiro en tienda Copiapó"}


def cargar_config(path: Path = CONFIG_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def es_neumaticos(items) -> bool:
    """True si algún ítem es un neumático (para usar la firma de neumáticos)."""
    return any("neum" in str(i.get("descripcion", "")).lower() for i in items or [])


def firma(cfg: dict, de: str | None = None, neumaticos: bool = False) -> list[str]:
    """Firma de todos los correos: contacto + datos de la empresa (RUT, giro, dirección, web).
    Con neumaticos=True, nombre y teléfono salen de cfg["remitente_neumaticos"]."""
    r = dict(cfg.get("remitente", {}) or {})
    if neumaticos:
        r.update({k: v for k, v in (cfg.get("remitente_neumaticos") or {}).items() if k in ("nombre", "telefono", "cargo") and v})
    malo = lambda x: not x or "edita config" in x or "ejemplo.cl" in x
    lin = [r.get("nombre"), r.get("cargo"), r.get("empresa") or cfg.get("empresa")]
    if r.get("razon_social"):
        lin.append(f"Razón social: {r['razon_social']}")
    if r.get("rut"):
        lin.append(f"RUT: {r['rut']}" + (f" · Giro: {r['giro']}" if r.get("giro") else ""))
    if r.get("direccion_despacho"):
        lin.append(f"Dirección: {r['direccion_despacho']}")
    if r.get("telefono"):
        lin.append(f"Teléfono / WhatsApp: {r['telefono']}")
    lin += [r.get("correo") or de, r.get("web")]
    return [x for x in lin if not malo(x)]


def _r(x: float) -> int:
    """Redondeo comercial (0,5 hacia arriba)."""
    return int(math.floor(x + 0.5))


def _num(v, nombre: str) -> float:
    if not isinstance(v, (int, float)) or isinstance(v, bool) or v < 0:
        raise ValueError(f"{nombre} debe ser un número >= 0 (recibido: {v!r})")
    return v


def _host_valido(url: str, dominios: list[str]) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in dominios)


def precio_pendiente(cfg: dict, op: dict) -> bool:
    """True si el proveedor cotiza a pedido (no publica precios) y aún no hay precio."""
    prov = next((p for p in cfg["proveedores"] if p["id"] == str(op.get("proveedor", "")).lower()), None)
    return bool(prov and not prov.get("precios_publicos", True) and not op.get("precio_unitario"))


def evaluar_oferta(cfg: dict, op: dict, plazo_dias: float | None = None) -> dict:
    """Puntaje 0-100, semáforo, bloqueos (impiden aprobar) y alertas (revisar)."""
    bloqueos, alertas, pts = [], [], 0
    provs = {p["id"]: p for p in cfg["proveedores"]}
    prov = provs.get(str(op.get("proveedor", "")).lower())

    if not prov:
        bloqueos.append(f"Proveedor no autorizado: {op.get('proveedor')}")
    elif not _host_valido(op.get("url", ""), prov["dominios"]):
        bloqueos.append("El link no corresponde al sitio oficial del proveedor")
    elif prov["tipo"] in ("retail", "distribuidor"):
        pts += 40
    else:  # marketplace (Mercado Libre)
        reglas = cfg["mercadolibre"]
        v = op.get("vendedor_ml") or {}
        tipo = v.get("tipo", "otro")
        if tipo not in reglas["tipos_vendedor_aceptados"]:
            bloqueos.append("Vendedor de Mercado Libre sin Tienda Oficial ni MercadoLíder Gold/Platinum")
        else:
            pts += reglas["tipos_vendedor_aceptados"][tipo]
        pct = v.get("pct_positivas")
        if pct is None or pct < reglas["min_pct_positivas"]:
            alertas.append(f"Calificaciones positivas {pct if pct is not None else '?'}% (mínimo {reglas['min_pct_positivas']}%)")
            pts -= 10
        ventas = v.get("ventas")
        if ventas is None or ventas < reglas["min_ventas"]:
            alertas.append(f"Ventas del vendedor: {ventas if ventas is not None else '?'} (mínimo {reglas['min_ventas']})")
            pts -= 5
        if reglas["exigir_compra_protegida"] and not v.get("compra_protegida"):
            bloqueos.append("Sin Compra Protegida de Mercado Libre")

    coin = op.get("coincidencia")
    if coin == "exacta":
        pts += 25
    elif coin == "equivalente":
        pts += 12
        alertas.append("Producto equivalente, no idéntico: confirmar con el cliente")
    else:
        bloqueos.append("El producto no coincide claramente con lo solicitado")

    if op.get("stock_confirmado"):
        pts += 10
    else:
        alertas.append("Stock no confirmado")

    entrega = op.get("entrega")
    dias = op.get("dias_entrega")
    if entrega in ENTREGAS_OK:
        pts += 10
        if isinstance(dias, (int, float)) and not isinstance(dias, bool):
            if plazo_dias and dias > plazo_dias:
                alertas.append(f"Entrega en {dias} días supera el plazo pedido ({plazo_dias} días)")
            else:
                pts += 5
        else:
            alertas.append("Plazo de entrega no informado")
    elif entrega == "no_disponible":
        bloqueos.append("Sin despacho ni retiro en Copiapó")
    else:
        alertas.append("Entrega a Copiapó no confirmada")

    if precio_pendiente(cfg, op):
        alertas.append(f"Precio pendiente: pedir cotización a {prov['nombre']} e ingresarlo en el panel")
    elif op.get("precio_verificado"):
        pts += 10
    else:
        alertas.append("Precio no verificado en la página del producto")

    if op.get("emite_factura") is False:
        alertas.append("Sin factura: el IVA no se recupera (ya considerado en el costo)")

    pts = max(0, min(100, pts))
    if bloqueos or pts < cfg["umbral_amarillo"]:
        sem = "rojo"
    elif pts >= cfg["umbral_verde"] and not alertas:
        sem = "verde"  # verde = se puede aprobar sin leer nada más
    else:
        sem = "amarillo"
    return {"puntaje": pts, "semaforo": sem, "bloqueos": bloqueos, "alertas": alertas}


def calcular_precio(cfg: dict, op: dict, cantidad: float) -> dict:
    """Costo real, precio de venta neto con margen, y ganancia."""
    _num(cantidad, "cantidad")
    if cantidad == 0:
        raise ValueError("cantidad debe ser mayor que 0")
    if precio_pendiente(cfg, op):
        return {"pendiente": True, "desembolso": 0, "costo_neto": 0, "venta_unitario_neto": 0,
                "venta_neto": 0, "ganancia_neta": 0}
    unit = _num(op.get("precio_unitario"), "precio_unitario")
    envio = _num(op.get("costo_envio", 0) or 0, "costo_envio")
    iva = cfg["iva_pct"] / 100
    m = cfg["margen_pct"] / 100

    desembolso = _r(unit * cantidad + envio)  # lo que se paga al proveedor
    recupera_iva = cfg["precios_proveedor_incluyen_iva"] and op.get("emite_factura", True) is not False
    div = (1 + iva) if recupera_iva else 1
    costo_prod = _r(unit * cantidad / div) if cfg["precios_proveedor_incluyen_iva"] else _r(unit * cantidad)
    costo_envio = _r(envio / div) if cfg["precios_proveedor_incluyen_iva"] else _r(envio)
    costo_neto = costo_prod + costo_envio
    base = costo_neto if cfg["margen_incluye_envio"] else costo_prod
    venta_unit = math.ceil((base * (1 + m) + (0 if cfg["margen_incluye_envio"] else costo_envio)) / cantidad)
    venta_neto = venta_unit * cantidad
    return {
        "desembolso": desembolso,
        "costo_neto": costo_neto,
        "venta_unitario_neto": venta_unit,
        "venta_neto": _r(venta_neto),
        "ganancia_neta": _r(venta_neto - costo_neto),
    }


def _mejor(opciones: list[dict]) -> int:
    orden = {"verde": 0, "amarillo": 1, "rojo": 2}
    return min(range(len(opciones)), key=lambda i: (
        orden[opciones[i]["eval"]["semaforo"]], len(opciones[i]["eval"]["alertas"]),
        bool(opciones[i]["precio"].get("pendiente")), opciones[i]["precio"]["venta_neto"]))


def armar_propuesta(cfg: dict, solicitud: dict, items: list[dict], sin_oferta: list[dict] | None = None,
                    resumen: str = "") -> dict:
    plazo = solicitud.get("plazo_dias")
    plazo = plazo if isinstance(plazo, (int, float)) and plazo > 0 else None
    salida = []
    for n, it in enumerate(items, 1):
        cant = it.get("cantidad")
        _num(cant, f"cantidad del ítem {n}")
        ops = []
        for op in it.get("opciones") or []:
            ops.append({**op, "proveedor_nombre": next((p["nombre"] for p in cfg["proveedores"]
                                                         if p["id"] == str(op.get("proveedor", "")).lower()), op.get("proveedor")),
                        "eval": evaluar_oferta(cfg, op, plazo), "precio": calcular_precio(cfg, op, cant)})
        if not ops:
            raise ValueError(f"El ítem {n} no tiene opciones; muévelo a sin_oferta")
        idx = it.get("elegida")
        if not isinstance(idx, int) or not 0 <= idx < len(ops):
            idx = _mejor(ops)
        salida.append({"n": n, "descripcion": it.get("descripcion", ""), "cantidad": cant,
                       "unidad": it.get("unidad", "unidad"), "comentario": it.get("comentario", ""),
                       "opciones": ops, "elegida": idx,
                       "aprobado": ops[idx]["eval"]["semaforo"] == "verde"})
    ahora = datetime.now()
    return {
        "id": "PROP-" + ahora.strftime("%Y%m%d-%H%M%S"),
        "fecha": ahora.strftime("%d-%m-%Y %H:%M"),
        "valida_hasta": (date.today() + timedelta(days=cfg["validez_oferta_dias"])).strftime("%d-%m-%Y"),
        "empresa": cfg["empresa"], "iva_pct": cfg["iva_pct"], "margen_pct": cfg["margen_pct"],
        # para recalcular en el panel cuando el dueño ingresa un precio cotizado
        "calculo": {k: cfg[k] for k in ("iva_pct", "margen_pct", "margen_incluye_envio",
                                        "precios_proveedor_incluyen_iva")},
        "remitente": cfg.get("remitente", {}), "firma": firma(cfg), "condiciones": cfg.get("condiciones", {}),
        "gmail_cuenta": cfg.get("gmail_cuenta"),
        "solicitud": solicitud, "items": salida, "sin_oferta": sin_oferta or [], "resumen_agente": resumen,
        "totales_sugeridos": totales(cfg, salida),
    }


def totales(cfg: dict, items: list[dict]) -> dict:
    ap = [it["opciones"][it["elegida"]]["precio"] for it in items
          if it["aprobado"] and not it["opciones"][it["elegida"]]["precio"].get("pendiente")]
    neto = sum(p["venta_neto"] for p in ap)
    iva = _r(neto * cfg["iva_pct"] / 100)
    return {"items_aprobados": len(ap), "venta_neto": neto, "iva": iva, "venta_total": neto + iva,
            "desembolso": sum(p["desembolso"] for p in ap), "ganancia_neta": sum(p["ganancia_neta"] for p in ap)}


def guardar_propuesta(prop: dict) -> dict:
    SALIDA.mkdir(exist_ok=True)
    js = SALIDA / f"{prop['id']}.json"
    js.write_text(json.dumps(prop, ensure_ascii=False, indent=2), encoding="utf-8")
    datos = json.dumps(prop, ensure_ascii=False).replace("</", "<\\/")
    correo_js = (BASE / "panel_correo.js").read_text(encoding="utf-8")

    def rellenar(plantilla: Path) -> str:
        return (plantilla.read_text(encoding="utf-8").replace("/*__PROPUESTA__*/{}", datos, 1)
                .replace("/*__CORREO__*/", correo_js, 1))
    html = rellenar(PLANTILLA)
    panel = SALIDA / f"{prop['id']}.html"
    panel.write_text(html, encoding="utf-8")
    mision = SALIDA / f"{prop['id']}-mision.html"
    mision.write_text(rellenar(PLANTILLA_MISION), encoding="utf-8")
    return {"json": str(js), "panel": str(panel), "mision": str(mision)}
