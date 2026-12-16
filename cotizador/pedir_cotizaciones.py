"""Envía solicitudes de cotización a proveedores desde tu correo.

Los productos salen de una propuesta del agente o de un CSV. El correo NUNCA
menciona al cliente final: solo productos, cantidades y entrega en Copiapó.

Ejemplos:
    # Ver los correos sin enviar nada (por defecto):
    python pedir_cotizaciones.py --propuesta propuestas/PROP-....json --rubro neumaticos

    # Solo los ítems sin precio o sin oferta, a Salfa, y enviarlos de verdad:
    python pedir_cotizaciones.py --propuesta propuestas/PROP-....json --solo-pendientes --a Salfa --enviar

    # Solo los neumáticos de la propuesta, a todos los proveedores de neumáticos:
    python pedir_cotizaciones.py --propuesta propuestas/PROP-....json --filtro neumatico --rubro neumaticos

    # Desde un CSV propio (columnas: descripcion,cantidad,unidad):
    python pedir_cotizaciones.py --items mis_items.csv --rubro epp --enviar

Credenciales (no se guardan en archivos), por ejemplo con Gmail y una contraseña de aplicación:
    export SMTP_USUARIO="tucorreo@gmail.com"
    export SMTP_CLAVE="xxxx xxxx xxxx xxxx"
    # opcionales: SMTP_SERVIDOR (smtp.gmail.com), SMTP_PUERTO (587)
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import os
import smtplib
import ssl
import sys
import time
import unicodedata
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path

import motor

BASE = Path(__file__).resolve().parent
PROVEEDORES = BASE / "correos" / "proveedores.csv"
REGISTRO = BASE / "correos" / "enviados.csv"
BORRADORES = BASE / "correos" / "borradores"


def _norm(t: str) -> str:
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower().strip()


def _cant(v) -> str:
    return str(int(v)) if isinstance(v, (int, float)) and float(v).is_integer() else str(v)


# ---------- datos de entrada ----------

def items_desde_propuesta(ruta: Path, solo_pendientes: bool) -> tuple[list[dict], str]:
    prop = json.loads(ruta.read_text(encoding="utf-8"))
    items = []
    for it in prop["items"]:
        op = it["opciones"][it["elegida"]]
        pendiente = op["precio"].get("pendiente") or op["eval"]["semaforo"] != "verde"
        if solo_pendientes and not pendiente:
            continue
        items.append({"descripcion": it["descripcion"], "cantidad": it["cantidad"], "unidad": it.get("unidad", "unidad")})
    for s in prop.get("sin_oferta", []):  # lo que no se encontró en la web: justo lo que conviene preguntar
        items.append({"descripcion": s["descripcion"], "cantidad": s.get("cantidad", ""), "unidad": s.get("unidad", "")})
    return items, prop["id"].replace("PROP-", "SC-")


def items_desde_csv(ruta: Path) -> tuple[list[dict], str]:
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        filas = [r for r in csv.DictReader(f) if (r.get("descripcion") or "").strip()]
    if not filas:
        sys.exit(f"{ruta} no tiene filas con 'descripcion'")
    items = [{"descripcion": r["descripcion"].strip(), "cantidad": (r.get("cantidad") or "").strip(),
              "unidad": (r.get("unidad") or "").strip()} for r in filas]
    return items, "SC-" + datetime.now().strftime("%Y%m%d-%H%M")


def elegir_proveedores(rubro: str | None, nombres: str | None, archivo: Path = PROVEEDORES) -> list[dict]:
    with open(archivo, encoding="utf-8-sig", newline="") as f:
        provs = [p for p in csv.DictReader(f) if _norm(p.get("activo", "si")) in {"si", "s", "1", "x", ""}]
    if nombres:
        quiero = {_norm(n) for n in nombres.split(",")}
        provs = [p for p in provs if _norm(p["empresa"]) in quiero]
    if rubro:
        provs = [p for p in provs if _norm(rubro) in [_norm(r) for r in p.get("rubros", "").split(";")]]
    sin_correo = [p["empresa"] for p in provs if "@" not in (p.get("correo") or "")]
    if sin_correo:
        print(f"Aviso: sin correo en {archivo.name}, se omiten: {', '.join(sin_correo)}")
    return [p for p in provs if "@" in (p.get("correo") or "")]


# ---------- correo ----------

def armar_correo(cfg: dict, prov: dict, items: list[dict], ref: str, de: str) -> EmailMessage:
    r = cfg.get("remitente", {})
    plazo = (date.today() + timedelta(days=cfg.get("correos", {}).get("dias_para_responder", 2))).strftime("%d-%m-%Y")
    destino = f"{cfg['destino']['ciudad']}, Región de {cfg['destino']['region']}"
    saludo = f"Estimado/a {prov['contacto']}" if prov.get("contacto") else f"Estimados {prov['empresa']}"
    pedir = ["Precio unitario, indicando si es neto o con IVA", "Marca y modelo ofrecido",
             "Stock disponible", f"Plazo de entrega en {cfg['destino']['ciudad']} (despacho o retiro) y costo de despacho",
             "Validez de la oferta y condiciones de pago", "Si emiten factura"]
    firma = [x for x in [r.get("nombre"), r.get("cargo"), r.get("empresa"), r.get("telefono"), r.get("correo") or de]
             if x and "edita config" not in x and "ejemplo.cl" not in x]  # no firmar con datos de ejemplo

    filas_txt = "\n".join(f"{n}. {i['descripcion']} — {_cant(i['cantidad'])} {i['unidad']}".rstrip(" —")
                          for n, i in enumerate(items, 1))
    texto = (f"{saludo}:\n\nJunto con saludar, solicitamos cotización de los siguientes productos, "
             f"con entrega en {destino} (ref. {ref}):\n\n{filas_txt}\n\n"
             "Por favor indicar para cada ítem:\n" + "\n".join(f"- {p}" for p in pedir) +
             "\n\nSi no cuentan con algún ítem, agradecemos indicarlo o sugerir un equivalente.\n"
             f"Agradeceremos su respuesta antes del {plazo}.\n\nSaludos cordiales,\n" + "\n".join(firma))

    e = html.escape
    filas_html = "".join(
        f"<tr><td style='padding:4px 8px;border:1px solid #ccc'>{n}</td>"
        f"<td style='padding:4px 8px;border:1px solid #ccc'>{e(i['descripcion'])}</td>"
        f"<td style='padding:4px 8px;border:1px solid #ccc;text-align:right'>{e(_cant(i['cantidad']))}</td>"
        f"<td style='padding:4px 8px;border:1px solid #ccc'>{e(i['unidad'])}</td></tr>"
        for n, i in enumerate(items, 1))
    cuerpo_html = (
        f"<p>{e(saludo)}:</p><p>Junto con saludar, solicitamos cotización de los siguientes productos, "
        f"con entrega en {e(destino)} (ref. {e(ref)}):</p>"
        "<table style='border-collapse:collapse;font-family:Arial,sans-serif;font-size:14px'>"
        "<tr><th style='padding:4px 8px;border:1px solid #ccc'>N°</th><th style='padding:4px 8px;border:1px solid #ccc'>Descripción</th>"
        "<th style='padding:4px 8px;border:1px solid #ccc'>Cantidad</th><th style='padding:4px 8px;border:1px solid #ccc'>Unidad</th></tr>"
        f"{filas_html}</table><p>Por favor indicar para cada ítem:</p><ul>" + "".join(f"<li>{e(p)}</li>" for p in pedir) +
        "</ul><p>Si no cuentan con algún ítem, agradecemos indicarlo o sugerir un equivalente.<br>"
        f"Agradeceremos su respuesta antes del {e(plazo)}.</p><p>Saludos cordiales,<br>" + "<br>".join(e(x) for x in firma) + "</p>")

    msg = EmailMessage()
    msg["Subject"] = f"Solicitud de cotización {ref} — {len(items)} ítem{'s' if len(items) != 1 else ''} — entrega en {cfg['destino']['ciudad']}"
    msg["From"] = formataddr((r.get("nombre") or r.get("empresa") or "", de))
    msg["To"] = prov["correo"].strip()
    if r.get("correo") and r["correo"] != de:
        msg["Reply-To"] = r["correo"]
    msg["Message-ID"] = make_msgid(domain=de.rsplit("@", 1)[-1] if "@" in de else None)
    msg.set_content(texto)
    msg.add_alternative(f"<html><body style='font-family:Arial,sans-serif'>{cuerpo_html}</body></html>", subtype="html")
    return msg


# ---------- registro y envío ----------

def ya_enviado(ref: str, correo: str) -> bool:
    if not REGISTRO.exists():
        return False
    with open(REGISTRO, encoding="utf-8", newline="") as f:
        return any(r["ref"] == ref and r["correo"].lower() == correo.lower() and r["estado"] == "enviado"
                   for r in csv.DictReader(f))


def registrar(ref: str, prov: dict, asunto: str, estado: str) -> None:
    nuevo = not REGISTRO.exists()
    with open(REGISTRO, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(["fecha", "ref", "empresa", "correo", "asunto", "estado"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), ref, prov["empresa"], prov["correo"], asunto, estado])


def conectar() -> smtplib.SMTP:
    usuario, clave = os.environ.get("SMTP_USUARIO"), os.environ.get("SMTP_CLAVE")
    if not usuario or not clave:
        sys.exit("Faltan SMTP_USUARIO y SMTP_CLAVE (ver ayuda: python pedir_cotizaciones.py -h)")
    servidor = os.environ.get("SMTP_SERVIDOR", "smtp.gmail.com")
    puerto = int(os.environ.get("SMTP_PUERTO", "587"))
    ctx = ssl.create_default_context()
    if puerto == 465:
        s = smtplib.SMTP_SSL(servidor, puerto, context=ctx, timeout=30)
    else:
        s = smtplib.SMTP(servidor, puerto, timeout=30)
        if puerto == 587:
            s.starttls(context=ctx)
    s.login(usuario, clave)
    return s


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    fuente = ap.add_mutually_exclusive_group(required=True)
    fuente.add_argument("--propuesta", type=Path, help="propuestas/PROP-....json generada por el agente")
    fuente.add_argument("--items", type=Path, help="CSV con columnas descripcion,cantidad,unidad")
    ap.add_argument("--solo-pendientes", action="store_true", help="con --propuesta: solo ítems sin verde o sin precio")
    ap.add_argument("--filtro", help="solo ítems que contengan estas palabras, separadas por coma (p. ej. 'neumatico,llanta')")
    ap.add_argument("--rubro", help="enviar a proveedores de este rubro (p. ej. neumaticos, epp, ferreteria)")
    ap.add_argument("--a", help="nombres de proveedores separados por coma (p. ej. 'Salfa,Construmart')")
    ap.add_argument("--proveedores", type=Path, default=PROVEEDORES, help="lista de proveedores (CSV)")
    ap.add_argument("--enviar", action="store_true", help="enviar de verdad (sin esto solo muestra y guarda borradores)")
    ap.add_argument("--reenviar", action="store_true", help="volver a enviar aunque ya se haya enviado esta referencia")
    args = ap.parse_args()
    if not args.rubro and not args.a:
        ap.error("indica --rubro o --a para elegir a quién enviar")

    cfg = motor.cargar_config()
    items, ref = items_desde_propuesta(args.propuesta, args.solo_pendientes) if args.propuesta else items_desde_csv(args.items)
    if args.filtro:
        claves = [_norm(w) for w in args.filtro.split(",") if w.strip()]
        items = [i for i in items if any(k in _norm(i["descripcion"]) for k in claves)]
    if not items:
        sys.exit("No hay ítems que cotizar.")
    provs = elegir_proveedores(args.rubro, args.a, args.proveedores)
    if not provs:
        sys.exit(f"Ningún proveedor con correo para ese filtro. Completa {args.proveedores}")
    if not args.reenviar:
        repetidos = [p["empresa"] for p in provs if ya_enviado(ref, p["correo"])]
        if repetidos:
            print(f"Ya enviados para {ref} (se omiten; usa --reenviar): {', '.join(repetidos)}")
        provs = [p for p in provs if p["empresa"] not in repetidos]
    lim = cfg.get("correos", {})
    if len(provs) > lim.get("maximo_por_ejecucion", 30):
        sys.exit(f"Son {len(provs)} proveedores; el máximo por ejecución es {lim.get('maximo_por_ejecucion', 30)}.")

    de = os.environ.get("SMTP_USUARIO") or cfg.get("remitente", {}).get("correo") or "tu-correo@ejemplo.cl"
    msgs = [(p, armar_correo(cfg, p, items, ref, de)) for p in provs]
    BORRADORES.mkdir(parents=True, exist_ok=True)
    for p, m in msgs:
        (BORRADORES / f"{ref}-{_norm(p['empresa']).replace(' ', '_')}.eml").write_bytes(bytes(m))

    print(f"\nReferencia {ref} · {len(items)} ítems · {len(msgs)} proveedores\n")
    print(msgs[0][1].get_body(("plain",)).get_content())
    print("\nDestinatarios:\n" + "\n".join(f"  - {p['empresa']} <{p['correo']}>" for p, _ in msgs))
    print(f"\nBorradores .eml en {BORRADORES}")

    if not args.enviar:
        print("\nNo se envió nada. Agrega --enviar para enviarlos.")
        return
    if input(f"\n¿Enviar {len(msgs)} correo(s) ahora? Escribe 'si' para confirmar: ").strip().lower() != "si":
        print("Cancelado.")
        return

    try:
        smtp = conectar()
    except smtplib.SMTPAuthenticationError:
        sys.exit("El servidor rechazó usuario o clave. En Gmail usa una 'contraseña de aplicación', no tu clave normal.")
    except (OSError, smtplib.SMTPException) as e:
        sys.exit(f"No se pudo conectar al servidor de correo: {e}")
    try:
        for n, (p, m) in enumerate(msgs):
            try:
                smtp.send_message(m)
                registrar(ref, p, m["Subject"], "enviado")
                print(f"  ✓ {p['empresa']}")
            except smtplib.SMTPException as e:
                registrar(ref, p, m["Subject"], f"error: {e}")
                print(f"  ✗ {p['empresa']}: {e}")
            if n < len(msgs) - 1:
                time.sleep(lim.get("segundos_entre_envios", 20))
    finally:
        smtp.quit()
    print(f"Registro en {REGISTRO}")


if __name__ == "__main__":
    main()
