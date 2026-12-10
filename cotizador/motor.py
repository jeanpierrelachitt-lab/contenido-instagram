"""Motor de cotización determinista para productos mineros (CLP).

Todos los montos se calculan aquí, nunca en el modelo: el agente solo
elige productos, cantidades y región, y este módulo hace las cuentas.
"""

from __future__ import annotations

import json
import math
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent
CATALOGO_PATH = BASE / "catalogo.json"
SALIDA = BASE / "cotizaciones"


def cargar_catalogo(path: Path = CATALOGO_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _r(x: float) -> int:
    """Redondeo comercial (0,5 hacia arriba), igual que Math.round en la web."""
    return int(math.floor(x + 0.5))


def _norm(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sin_tildes.lower()


def clp(monto: int | float) -> str:
    """Formatea como peso chileno: $1.234.567"""
    return "$" + f"{round(monto):,}".replace(",", ".")


def buscar_productos(cat: dict, consulta: str = "", categoria: str = "") -> list[dict]:
    palabras = _norm(consulta).split()
    resultado = []
    for p in cat["productos"]:
        if categoria and _norm(categoria) not in _norm(p["categoria"]):
            continue
        texto = _norm(f'{p["sku"]} {p["nombre"]} {p["categoria"]}')
        if all(w in texto for w in palabras):
            resultado.append(p)
    return resultado


def _region(cat: dict, region: str) -> tuple[str, int]:
    regiones = cat["despacho"]["regiones"]
    if _norm(region).strip() in {"rm", "santiago", "region metropolitana"}:
        region = "Metropolitana"
    for nombre, costo in regiones.items():
        if _norm(region) and _norm(region) in _norm(nombre):
            return nombre, costo
    return "Otra", regiones["Otra"]


def calcular_cotizacion(cat: dict, items: list[dict], region: str, faena_remota: bool = False) -> dict:
    """items: [{"sku": str, "cantidad": number}]. Lanza ValueError si algo no cuadra."""
    if not items:
        raise ValueError("La cotización no tiene productos.")
    por_sku = {p["sku"].upper(): p for p in cat["productos"]}
    lineas, neto = [], 0
    for it in items:
        sku = str(it.get("sku", "")).upper()
        cantidad = it.get("cantidad")
        if sku not in por_sku:
            raise ValueError(f"SKU desconocido: {sku}")
        if not isinstance(cantidad, (int, float)) or cantidad <= 0:
            raise ValueError(f"Cantidad inválida para {sku}: {cantidad}")
        p = por_sku[sku]
        pct = max((d["pct"] for d in p.get("descuentos", []) if cantidad >= d["min"]), default=0)
        bruto = _r(p["precio_neto"] * cantidad)
        descuento = _r(bruto * pct / 100)
        total_linea = bruto - descuento
        neto += total_linea
        lineas.append({
            "sku": p["sku"], "nombre": p["nombre"], "unidad": p["unidad"],
            "cantidad": cantidad, "precio_unitario": p["precio_neto"],
            "descuento_pct": pct, "descuento": descuento, "total": total_linea,
            "plazo_dias": p["plazo_dias"],
        })

    d = cat["despacho"]
    region_nombre, despacho = _region(cat, region)
    if faena_remota:
        despacho = _r(despacho * (1 + d["recargo_faena_remota_pct"] / 100))
    despacho_gratis = neto >= d["gratis_sobre_neto"]
    if despacho_gratis:
        despacho = 0

    subtotal = neto + despacho
    iva = _r(subtotal * cat["iva_pct"] / 100)
    return {
        "lineas": lineas,
        "neto_productos": neto,
        "region": region_nombre,
        "faena_remota": faena_remota,
        "despacho": despacho,
        "despacho_gratis": despacho_gratis,
        "subtotal_neto": subtotal,
        "iva_pct": cat["iva_pct"],
        "iva": iva,
        "total": subtotal + iva,
        "plazo_entrega_dias": max(l["plazo_dias"] for l in lineas),
        "validez_dias": cat["validez_dias"],
    }


def a_markdown(cat: dict, cot: dict, cliente: dict, numero: str, observaciones: str = "") -> str:
    hoy = date.today()
    vence = hoy + timedelta(days=cot["validez_dias"])
    filas = "\n".join(
        f'| {l["sku"]} | {l["nombre"]} | {l["cantidad"]} {l["unidad"]} | {clp(l["precio_unitario"])} '
        f'| {l["descuento_pct"]}% | {clp(l["total"])} |'
        for l in cot["lineas"]
    )
    despacho_txt = "Sin costo" if cot["despacho_gratis"] else clp(cot["despacho"])
    remota = " (faena remota)" if cot["faena_remota"] else ""
    return f"""# Cotización {numero}

**{cat["empresa"]}**
Fecha: {hoy:%d-%m-%Y} · Válida hasta: {vence:%d-%m-%Y}

## Cliente
- Empresa: {cliente.get("empresa", "-")}
- RUT: {cliente.get("rut", "-")}
- Contacto: {cliente.get("contacto", "-")}
- Email / teléfono: {cliente.get("email", "-")}

## Detalle
| SKU | Producto | Cantidad | Precio unit. neto | Desc. | Total neto |
|---|---|---|---|---|---|
{filas}

| | |
|---|---|
| Neto productos | {clp(cot["neto_productos"])} |
| Despacho a {cot["region"]}{remota} | {despacho_txt} |
| Subtotal neto | {clp(cot["subtotal_neto"])} |
| IVA {cot["iva_pct"]}% | {clp(cot["iva"])} |
| **Total** | **{clp(cot["total"])}** |

Plazo de entrega estimado: {cot["plazo_entrega_dias"]} días hábiles.
{f"Observaciones: {observaciones}" if observaciones else ""}
"""


def guardar_cotizacion(cat: dict, cliente: dict, items: list[dict], region: str,
                       faena_remota: bool = False, observaciones: str = "") -> dict:
    cot = calcular_cotizacion(cat, items, region, faena_remota)
    numero = "COT-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    SALIDA.mkdir(exist_ok=True)
    md = SALIDA / f"{numero}.md"
    md.write_text(a_markdown(cat, cot, cliente, numero, observaciones), encoding="utf-8")
    (SALIDA / f"{numero}.json").write_text(
        json.dumps({"numero": numero, "cliente": cliente, **cot}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return {"numero": numero, "archivo": str(md), "total": cot["total"], "total_clp": clp(cot["total"])}
