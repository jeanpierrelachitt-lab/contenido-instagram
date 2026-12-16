"""Envío y seguimiento automático de solicitudes de cotización a proveedores.

Cada 15 minutos (configurable): envía lo pendiente, revisa tu correo buscando las respuestas
de los proveedores, te avisa por correo cuando alguien responde y manda un recordatorio
(en el mismo hilo) a quien no ha respondido después de X horas hábiles.

    # 1) Registrar una solicitud (se envía sola en el siguiente ciclo):
    python seguimiento.py nueva --items neumaticos.csv --rubro neumaticos
    #    ...o si ya la enviaste a mano desde Gmail con una referencia, solo seguirla:
    python seguimiento.py nueva --items neumaticos.csv --rubro neumaticos --ref SC-20261216-NEU1 --ya-enviada

    # 2) Dejarlo corriendo (revisa cada 15 min; Ctrl+C para detener):
    python seguimiento.py

    # Ver cómo va / cerrar una solicitud:
    python seguimiento.py estado
    python seguimiento.py cerrar SC-20261216-NEU1

    # Para el Programador de tareas (Windows) o cron (Mac/Linux): un solo ciclo y termina
    python seguimiento.py --una-vez

Credenciales: las mismas de pedir_cotizaciones.py (SMTP_USUARIO y SMTP_CLAVE, contraseña de
aplicación de Gmail) y tener IMAP activado en Gmail. No se guardan en archivos.
"""

from __future__ import annotations

import argparse
import email
import json
import os
import re
import smtplib
import sys
import time
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import formataddr, make_msgid, parseaddr
from pathlib import Path

import motor
import pedir_cotizaciones as pc
from bandeja import _dec, _norm, _texto, conectar_imap

BASE = Path(__file__).resolve().parent
ESTADO = BASE / "correos" / "seguimiento.json"
RESPUESTAS = BASE / "correos" / "respuestas"
FMT = "%Y-%m-%d %H:%M"


def cfg_seg(cfg: dict) -> dict:
    return {"cada_min": 15, "recordatorio_horas": 24, "max_recordatorios": 2, "horario": [8, 19],
            "dias_maximos": 7, "avisarme": True, **cfg.get("seguimiento", {})}


def cargar() -> dict:
    if ESTADO.exists():
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    return {"solicitudes": {}}


def guardar(est: dict) -> None:
    ESTADO.parent.mkdir(parents=True, exist_ok=True)
    tmp = ESTADO.with_suffix(".tmp")
    tmp.write_text(json.dumps(est, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(ESTADO)


def ahora() -> str:
    return datetime.now().strftime(FMT)


def horas_habiles(desde: str, hasta: datetime | None = None) -> float:
    """Horas transcurridas sin contar sábados ni domingos."""
    t, fin, h = datetime.strptime(desde, FMT), hasta or datetime.now(), 0.0
    while t < fin:
        paso = min(fin, t + timedelta(hours=1))
        if t.weekday() < 5:
            h += (paso - t).total_seconds() / 3600
        t = paso
    return h


def en_horario(s: dict) -> bool:
    n = datetime.now()
    return n.weekday() < 5 and s["horario"][0] <= n.hour < s["horario"][1]


# ---------- registrar ----------

def nueva(args) -> None:
    cfg = motor.cargar_config()
    if args.items:
        items, ref = pc.items_desde_csv(args.items)
    else:
        items, ref = pc.items_desde_propuesta(args.propuesta, args.solo_pendientes)
    ref = args.ref or ref
    if not re.match(r"^SC-[\w-]+$", ref):
        sys.exit("La referencia debe empezar con SC- (p. ej. SC-20261216-NEU1)")
    provs = pc.elegir_proveedores(args.rubro, args.a)
    if not provs:
        sys.exit("Ningún proveedor con correo para ese filtro (revisa correos/proveedores.csv)")
    est = cargar()
    if ref in est["solicitudes"]:
        sys.exit(f"{ref} ya está en seguimiento (usa otra --ref o 'cerrar {ref}')")
    est["solicitudes"][ref] = {
        "creada": ahora(), "estado": "abierta", "items": items,
        "proveedores": [{"empresa": p["empresa"], "correo": p["correo"].strip(), "contacto": p.get("contacto", ""),
                         "enviado": ahora() if args.ya_enviada else None, "message_ids": [], "asunto": "",
                         "recordatorios": 0, "ultimo_envio": ahora() if args.ya_enviada else None,
                         "respuestas": []} for p in provs]}
    guardar(est)
    print(f"{ref} en seguimiento: {len(items)} ítem(s) a {len(provs)} proveedor(es):")
    for p in provs:
        print(f"  - {p['empresa']} <{p['correo']}>")
    print("Ya enviada: solo se revisarán respuestas y recordatorios." if args.ya_enviada
          else "Se enviará en el próximo ciclo (python seguimiento.py).")


# ---------- un ciclo ----------

def _enviar(smtp, msg: EmailMessage, pausa: float) -> None:
    smtp.send_message(msg)
    time.sleep(pausa)


def recordatorio(cfg: dict, ref: str, sol: dict, p: dict, de: str) -> EmailMessage:
    r = cfg.get("remitente", {})
    firma = [x for x in [r.get("nombre"), r.get("cargo"), r.get("empresa"), r.get("telefono")]
             if x and "edita config" not in x]
    saludo = f"Estimado/a {p['contacto']}" if p.get("contacto") else f"Estimados {p['empresa']}"
    lista = "\n".join(f"- {i['descripcion']} — {pc._cant(i['cantidad'])} {i['unidad']}".rstrip(" —") for i in sol["items"])
    msg = EmailMessage()
    asunto = p.get("asunto") or f"Solicitud de cotización {ref}"
    msg["Subject"] = asunto if asunto.lower().startswith("re:") else "RE: " + asunto
    msg["From"] = formataddr((r.get("nombre") or r.get("empresa") or "", de))
    msg["To"] = p["correo"]
    if r.get("correo") and "@" in r["correo"] and "ejemplo" not in r["correo"] and r["correo"] != de:
        msg["Reply-To"] = r["correo"]
    msg["Message-ID"] = make_msgid(domain=de.rsplit("@", 1)[-1] if "@" in de else None)
    if p["message_ids"]:
        msg["In-Reply-To"] = p["message_ids"][-1]
        msg["References"] = " ".join(p["message_ids"])
    msg.set_content(f"{saludo}:\n\nJunto con saludar, les recordamos nuestra solicitud de cotización {ref}:\n\n{lista}\n\n"
                    "¿Nos podrían enviar su cotización, o indicarnos si no cuentan con estos productos?\n\n"
                    "Muchas gracias.\n\nSaludos cordiales,\n" + "\n".join(firma or ["Abastecimiento"]))
    return msg


def buscar_respuestas(est: dict, de: str) -> list[tuple[str, dict, dict]]:
    """Revisa la bandeja de entrada y asocia correos nuevos a solicitudes abiertas.
    Coincide por la referencia SC-... en el asunto o por estar en el mismo hilo."""
    abiertas = {ref: s for ref, s in est["solicitudes"].items() if s["estado"] == "abierta"}
    if not abiertas:
        return []
    vistos = set(est.setdefault("vistos", []))
    desde = min(datetime.strptime(s["creada"], FMT) for s in abiertas.values()) - timedelta(days=1)
    ids_nuestros = {mid: (ref, p) for ref, s in abiertas.items() for p in s["proveedores"] for mid in p["message_ids"]}
    nuevas = []
    m = conectar_imap()
    try:
        m.select("INBOX", readonly=True)
        _, datos = m.search(None, "SINCE", desde.strftime("%d-%b-%Y"))
        for num in (datos[0] or b"").split():
            _, partes = m.fetch(num, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT MESSAGE-ID IN-REPLY-TO REFERENCES)])")
            cab = next((x[1] for x in partes if isinstance(x, tuple)), b"")
            h = email.message_from_bytes(cab)
            mid = (h.get("Message-ID") or "").strip()
            remit = parseaddr(_dec(h.get("From")))[1].lower()
            if not mid or mid in vistos or remit == de.lower():
                continue
            asunto = _dec(h.get("Subject"))
            hilo = f"{h.get('In-Reply-To', '')} {h.get('References', '')}"
            ref = next((r for r in abiertas if r.lower() in asunto.lower()), None)
            prov = None
            if not ref:
                hit = next((ids_nuestros[x] for x in ids_nuestros if x in hilo), None)
                if hit:
                    ref, prov = hit
            if not ref:
                continue
            sol = abiertas[ref]
            prov = prov or next((p for p in sol["proveedores"] if p["correo"].lower() == remit), None) \
                or next((p for p in sol["proveedores"] if remit.rsplit("@", 1)[-1] == p["correo"].lower().rsplit("@", 1)[-1]
                         and not remit.endswith(("@gmail.com", "@hotmail.com", "@outlook.com", "@yahoo.com"))), None)
            _, completo = m.fetch(num, "(BODY.PEEK[])")
            crudo = next((x[1] for x in completo if isinstance(x, tuple)), b"")
            msg = email.message_from_bytes(crudo)
            carpeta = RESPUESTAS / ref
            carpeta.mkdir(parents=True, exist_ok=True)
            base = f"{datetime.now():%Y%m%d-%H%M%S}-{re.sub(r'[^\w.-]', '_', remit)}"
            (carpeta / f"{base}.eml").write_bytes(crudo)
            adj = []
            for parte in msg.walk():
                if parte.get_filename():
                    nombre = re.sub(r"[^\w.\- ]", "_", Path(_dec(parte.get_filename())).name or "adjunto")
                    (carpeta / f"{base}-{nombre}").write_bytes(parte.get_payload(decode=True) or b"")
                    adj.append(nombre)
            texto = _texto(msg)
            texto = re.split(r"\n(?:El .{5,80} escribió:|On .{5,80} wrote:|-----Original Message-----|De: )", texto)[0].strip()
            resp = {"fecha": ahora(), "de": remit, "asunto": asunto, "extracto": texto[:1500], "adjuntos": adj,
                    "archivo": str((carpeta / f"{base}.eml").relative_to(BASE))}
            if prov is None:  # respondió alguien que no estaba en la lista (p. ej. otro vendedor de la empresa)
                prov = {"empresa": remit, "correo": remit, "contacto": "", "enviado": None, "message_ids": [],
                        "asunto": asunto, "recordatorios": 0, "ultimo_envio": None, "respuestas": [], "externo": True}
                sol["proveedores"].append(prov)
            prov["respuestas"].append(resp)
            vistos.add(mid)
            nuevas.append((ref, prov, resp))
    finally:
        try:
            m.logout()
        except Exception:
            pass
    est["vistos"] = sorted(vistos)[-5000:]
    return nuevas


def aviso(cfg: dict, de: str, nuevas: list) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = f"[Cotizador] {len(nuevas)} respuesta(s) de proveedores: " + ", ".join(sorted({r for r, _, _ in nuevas}))
    msg["From"] = msg["To"] = de
    partes = []
    for ref, p, r in nuevas:
        partes.append(f"{ref} — {p['empresa']} <{r['de']}>\nAsunto: {r['asunto']}\n"
                      + (f"Adjuntos: {', '.join(r['adjuntos'])}\n" if r["adjuntos"] else "") + f"\n{r['extracto'][:800]}\n")
    msg.set_content("Llegaron respuestas a tus solicitudes de cotización:\n\n" + ("\n" + "-" * 40 + "\n").join(partes) +
                    "\nEstán guardadas en correos/respuestas/. Ver estado: python seguimiento.py estado")
    return msg


def ciclo(cfg: dict) -> None:
    s = cfg_seg(cfg)
    lim = cfg.get("correos", {})
    pausa = lim.get("segundos_entre_envios", 20)
    de = os.environ.get("SMTP_USUARIO", "")
    est = cargar()
    print(f"[{datetime.now():%d-%m %H:%M}] Revisando…")

    for ref, sol in est["solicitudes"].items():  # cerrar las viejas o completas
        if sol["estado"] != "abierta":
            continue
        if all(p["respuestas"] for p in sol["proveedores"] if not p.get("externo")):
            sol["estado"] = "completa"
            print(f"  {ref}: todos respondieron.")
        elif horas_habiles(sol["creada"]) > s["dias_maximos"] * 24:
            sol["estado"] = "vencida"
            print(f"  {ref}: pasaron {s['dias_maximos']} días; se deja de seguir.")
    guardar(est)

    # 1) respuestas
    try:
        nuevas = buscar_respuestas(est, de)
    except Exception as e:
        nuevas = []
        print(f"  No se pudo leer el correo: {e}")
    guardar(est)
    for ref, p, r in nuevas:
        print(f"  ✉ {ref}: respondió {p['empresa']} — {r['extracto'][:120]!r}")

    # 2) envíos pendientes y recordatorios
    porEnviar = []
    for ref, sol in est["solicitudes"].items():
        if sol["estado"] != "abierta":
            continue
        for p in sol["proveedores"]:
            if p.get("externo") or p["respuestas"]:
                continue
            if not p["enviado"]:
                porEnviar.append((ref, sol, p, "solicitud"))
            elif (p["recordatorios"] < s["max_recordatorios"] and en_horario(s)
                  and horas_habiles(p["ultimo_envio"] or p["enviado"]) >= s["recordatorio_horas"]):
                porEnviar.append((ref, sol, p, "recordatorio"))
    porEnviar = porEnviar[: lim.get("maximo_por_ejecucion", 30)]
    if porEnviar or (nuevas and s["avisarme"]):
        try:
            smtp = pc.conectar()
        except SystemExit as e:
            print(f"  {e}")
            return
        except (OSError, smtplib.SMTPException) as e:
            print(f"  No se pudo conectar para enviar: {e}")
            return
        try:
            for ref, sol, p, tipo in porEnviar:
                try:
                    if tipo == "solicitud":
                        prov = {"empresa": p["empresa"], "correo": p["correo"], "contacto": p.get("contacto", "")}
                        msg = pc.armar_correo(cfg, prov, sol["items"], ref, de)
                        _enviar(smtp, msg, pausa)
                        p["enviado"] = p["ultimo_envio"] = ahora()
                        p["asunto"] = str(msg["Subject"])
                        pc.registrar(ref, prov, msg["Subject"], "enviado")
                    else:
                        msg = recordatorio(cfg, ref, sol, p, de)
                        _enviar(smtp, msg, pausa)
                        p["recordatorios"] += 1
                        p["ultimo_envio"] = ahora()
                    p["message_ids"].append(str(msg["Message-ID"]))
                    print(f"  → {tipo} {ref} a {p['empresa']}")
                except smtplib.SMTPException as e:
                    print(f"  ✗ {p['empresa']}: {e}")
                guardar(est)
            if nuevas and s["avisarme"] and de:
                smtp.send_message(aviso(cfg, de, nuevas))
                print("  Aviso enviado a tu correo.")
        finally:
            try:
                smtp.quit()
            except Exception:
                pass
    guardar(est)


def estado(_args=None) -> None:
    est = cargar()
    if not est["solicitudes"]:
        print("No hay solicitudes en seguimiento.")
        return
    for ref, sol in est["solicitudes"].items():
        print(f"\n{ref} · {sol['estado']} · creada {sol['creada']} · {len(sol['items'])} ítem(s)")
        for p in sol["proveedores"]:
            if p["respuestas"]:
                r = p["respuestas"][-1]
                st = f"RESPONDIÓ {r['fecha']}" + (f" (adjuntos: {', '.join(r['adjuntos'])})" if r["adjuntos"] else "")
            elif p["enviado"]:
                st = f"enviado {p['enviado']}, sin respuesta" + (f", {p['recordatorios']} recordatorio(s)" if p["recordatorios"] else "")
            else:
                st = "por enviar"
            print(f"  - {p['empresa']:<40} {st}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    n = sub.add_parser("nueva", help="poner una solicitud en seguimiento")
    f = n.add_mutually_exclusive_group(required=True)
    f.add_argument("--items", type=Path, help="CSV con descripcion,cantidad,unidad")
    f.add_argument("--propuesta", type=Path, help="propuestas/PROP-....json")
    n.add_argument("--solo-pendientes", action="store_true")
    n.add_argument("--rubro")
    n.add_argument("--a", help="proveedores por nombre, separados por coma")
    n.add_argument("--ref", help="referencia SC-... (si ya la enviaste a mano, usa la misma)")
    n.add_argument("--ya-enviada", action="store_true", help="ya se envió a mano; solo seguir respuestas y recordar")
    sub.add_parser("estado", help="ver cómo van las solicitudes")
    c = sub.add_parser("cerrar", help="dejar de seguir una solicitud")
    c.add_argument("ref")
    ap.add_argument("--una-vez", action="store_true", help="un solo ciclo (para cron o el Programador de tareas)")
    args = ap.parse_args()

    if args.cmd == "nueva":
        if not args.rubro and not args.a:
            n.error("indica --rubro o --a")
        return nueva(args)
    if args.cmd == "estado":
        return estado()
    if args.cmd == "cerrar":
        est = cargar()
        if args.ref not in est["solicitudes"]:
            sys.exit(f"No existe {args.ref}")
        est["solicitudes"][args.ref]["estado"] = "cerrada"
        guardar(est)
        return print(f"{args.ref} cerrada.")

    cfg = motor.cargar_config()
    if not os.environ.get("SMTP_USUARIO") or not os.environ.get("SMTP_CLAVE"):
        sys.exit("Faltan SMTP_USUARIO y SMTP_CLAVE (ver: python seguimiento.py -h)")
    if args.una_vez:
        return ciclo(cfg)
    cada = max(int(cfg_seg(cfg)["cada_min"]), 1)
    print(f"Seguimiento automático cada {cada} min. Ctrl+C para detener.")
    try:
        while True:
            ciclo(cfg)
            time.sleep(cada * 60)
    except KeyboardInterrupt:
        print("\nSeguimiento detenido.")


if __name__ == "__main__":
    main()
