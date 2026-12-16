"""Arma mensajes de WhatsApp para pedir cotización a los proveedores que tienen celular.

Crea correos/whatsapp.html con un botón por proveedor: al pulsarlo se abre WhatsApp
(web o celular) con el mensaje escrito; tú lo revisas y lo envías.

    python whatsapp.py --items correos/neumaticos_roadwing.csv --rubro neumaticos,repuestos --ref SC-20261216-NEU1
    python whatsapp.py --propuesta propuestas/PROP-....json --solo-pendientes --a "Atacama Truck Parts,North Trucks"

Toma los celulares (+56 9 ...) de las columnas telefono y notas de correos/proveedores.csv,
incluidos proveedores marcados activo=no, porque muchos no publican correo pero sí WhatsApp.
"""

from __future__ import annotations

import argparse
import csv
import html
import re
import urllib.parse
import webbrowser
from pathlib import Path

import motor
import pedir_cotizaciones as pc

BASE = Path(__file__).resolve().parent
SALIDA = BASE / "correos" / "whatsapp.html"


def celulares(p: dict) -> list[str]:
    """Celulares chilenos (+56 9 XXXX XXXX) que aparezcan en teléfono o notas."""
    texto = f"{p.get('telefono', '')} {p.get('notas', '')}"
    nums = []
    for m in re.finditer(r"(?:\+?56[\s.-]*)?\b9[\s.-]*\d{4}[\s.-]*\d{4}\b", texto):
        d = re.sub(r"\D", "", m.group())
        d = d[-9:]
        if len(d) == 9 and d.startswith("9") and "56" + d not in nums:
            nums.append("56" + d)
    return nums


def mensaje(cfg: dict, p: dict, items: list[dict], ref: str) -> str:
    r = cfg.get("remitente", {})
    firma = ", ".join(x for x in [r.get("nombre"), r.get("empresa")] if x and "edita config" not in x)
    lista = "\n".join(f"{n}. {i['descripcion']} — {pc._cant(i['cantidad'])} {i['unidad']}".rstrip(" —")
                      for n, i in enumerate(items, 1))
    return (f"Hola {p.get('contacto') or p['empresa']}, junto con saludar{', le escribe ' + firma if firma else ''}. "
            f"Necesitamos cotizar con entrega en {cfg['destino']['ciudad']} (ref. {ref}):\n\n{lista}\n\n"
            "¿Nos puede indicar precio unitario (neto o con IVA), marca, stock, plazo de entrega y si emite factura? "
            "Muchas gracias.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    f = ap.add_mutually_exclusive_group(required=True)
    f.add_argument("--items", type=Path)
    f.add_argument("--propuesta", type=Path)
    ap.add_argument("--solo-pendientes", action="store_true")
    ap.add_argument("--rubro", help="uno o varios rubros separados por coma")
    ap.add_argument("--a", help="proveedores por nombre, separados por coma")
    ap.add_argument("--ref", help="referencia (usa la misma del correo para que calcen)")
    ap.add_argument("--no-abrir", action="store_true")
    args = ap.parse_args()
    if not args.rubro and not args.a:
        ap.error("indica --rubro o --a")

    cfg = motor.cargar_config()
    items, ref = pc.items_desde_csv(args.items) if args.items else pc.items_desde_propuesta(args.propuesta, args.solo_pendientes)
    ref = args.ref or ref
    with open(pc.PROVEEDORES, encoding="utf-8-sig", newline="") as fh:
        provs = list(csv.DictReader(fh))
    if args.a:
        quiero = {pc._norm(n) for n in args.a.split(",")}
        provs = [p for p in provs if pc._norm(p["empresa"]) in quiero]
    if args.rubro:
        rubros = {pc._norm(r) for r in args.rubro.split(",")}
        provs = [p for p in provs if rubros & {pc._norm(r) for r in p.get("rubros", "").split(";")}]
    con = [(p, celulares(p)) for p in provs]
    sin = [p["empresa"] for p, n in con if not n]
    con = [(p, n) for p, n in con if n]
    if not con:
        raise SystemExit("Ningún proveedor de ese filtro tiene celular en proveedores.csv")

    e = html.escape
    tarjetas = []
    for p, nums in con:
        txt = mensaje(cfg, p, items, ref)
        botones = "".join(f'<a class="b" target="_blank" rel="noopener" href="https://wa.me/{n}?text={urllib.parse.quote(txt)}">'
                          f'WhatsApp +{n[:2]} {n[2]} {n[3:7]} {n[7:]}</a>' for n in nums)
        tarjetas.append(f"<section><h2>{e(p['empresa'])}</h2><p class='r'>{e(p.get('rubros', '').replace(';', ' · '))}</p>"
                        f"{botones}</section>")
        print(f"{p['empresa']}: " + ", ".join(f"https://wa.me/{n}" for n in nums))
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>WhatsApp {e(ref)}</title><style>
body{{margin:0;font:16px/1.5 system-ui,sans-serif;background:#f4f5f2;color:#1c1c1a}}main{{max-width:720px;margin:0 auto;padding:20px 16px}}
h1{{font-size:22px;margin:0 0 4px}}pre{{white-space:pre-wrap;background:#fff;border:1px solid #ddd;border-radius:8px;padding:12px;font:15px/1.5 system-ui}}
section{{background:#fff;border:1px solid #ddd;border-radius:10px;padding:14px;margin:10px 0}}h2{{font-size:18px;margin:0}}.r{{color:#5f5f5a;margin:0 0 8px;font-size:14px}}
.b{{display:inline-block;background:#127c45;color:#fff;text-decoration:none;font-weight:600;border-radius:8px;padding:10px 14px;margin:4px 8px 0 0;min-height:44px}}
</style></head><body><main><h1>Consulta por WhatsApp · {e(ref)}</h1>
<p>Pulsa cada botón, revisa el mensaje en WhatsApp y envíalo.</p><pre>{e(mensaje(cfg, {'empresa': '[proveedor]'}, items, ref))}</pre>
{''.join(tarjetas)}{('<p>Sin celular: ' + e(', '.join(sin)) + '</p>') if sin else ''}</main></body></html>""", encoding="utf-8")
    print(f"\nPágina con los botones: {SALIDA}")
    if sin:
        print("Sin celular registrado: " + ", ".join(sin))
    if not args.no_abrir:
        webbrowser.open(SALIDA.as_uri())


if __name__ == "__main__":
    main()
