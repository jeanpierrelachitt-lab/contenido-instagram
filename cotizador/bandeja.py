"""Bandeja de cotizaciones: lee las solicitudes que llegan a tu correo, crea las propuestas
con el agente y te deja aprobarlas y enviarlas al cliente desde el panel.

    python bandeja.py                 # revisa el correo, crea propuestas y abre la bandeja en el navegador
    python bandeja.py --solo-ver      # lista las solicitudes nuevas sin procesarlas
    python bandeja.py --sin-revisar   # solo abre la bandeja (no lee el correo)

Nada se envía solo: cada propuesta sale cuando tú pulsas "Aprobar y enviar" y confirmas.
La respuesta va en el mismo hilo del correo de la minera.

Credenciales (las mismas de pedir_cotizaciones.py, no se guardan en archivos):
    export SMTP_USUARIO="tucorreo@gmail.com"
    export SMTP_CLAVE="xxxx xxxx xxxx xxxx"      # contraseña de aplicación de Gmail
    # opcionales: IMAP_SERVIDOR (imap.gmail.com), SMTP_SERVIDOR, SMTP_PUERTO
Requiere tener IMAP activado en Gmail (Configuración > Reenvío y correo POP/IMAP).
"""

from __future__ import annotations

import argparse
import csv
import email
import hashlib
import html
import imaplib
import json
import os
import re
import secrets
import smtplib
import sys
import threading
import time
import unicodedata
import webbrowser
from datetime import date, datetime, timedelta
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.utils import formataddr, getaddresses, make_msgid, parseaddr
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import motor

BASE = Path(__file__).resolve().parent
ENTRADA = BASE / "correos" / "entrada"
RECIBIDOS = BASE / "correos" / "recibidos.csv"
ENVIADOS = BASE / "correos" / "enviados_clientes.csv"
COPIAS = BASE / "correos" / "enviados_clientes"
ADJUNTOS_OK = {".pdf", ".xlsx", ".xlsm", ".docx", ".csv", ".txt"}
CORREO_RE = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[a-z]{2,}$", re.I)
ID_RE = re.compile(r"^PROP-\d{8}-\d{6}$")
_bloqueo = threading.Lock()
ESTADO = {"revisando": False, "ultimo": "", "mensaje": ""}


def _norm(t: str) -> str:
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()


def _dec(v) -> str:
    try:
        return str(make_header(decode_header(v or "")))
    except Exception:
        return v or ""


# ---------- leer el correo ----------

def _texto(msg: email.message.Message) -> str:
    plano, web = [], []
    for parte in msg.walk():
        if parte.is_multipart() or parte.get_filename():
            continue
        tipo = parte.get_content_type()
        if tipo not in ("text/plain", "text/html"):
            continue
        carga = parte.get_payload(decode=True) or b""
        txt = carga.decode(parte.get_content_charset() or "utf-8", errors="replace")
        (plano if tipo == "text/plain" else web).append(txt)
    if plano:
        return "\n".join(plano).strip()
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", "\n".join(web))
    t = re.sub(r"(?i)<br\s*/?>|</p>|</tr>|</div>", "\n", t)
    return html.unescape(re.sub(r"<[^>]+>", " ", t)).strip()


def es_solicitud(cfg: dict, de: str, asunto: str, cuerpo: str, adjuntos: list[str]) -> bool:
    b = cfg.get("bandeja", {})
    permitidos = [_norm(d).lstrip("@") for d in b.get("remitentes_permitidos", []) if d]
    if permitidos:
        dom = _norm(de.rsplit("@", 1)[-1])
        if not any(dom == p or dom.endswith("." + p) or _norm(de) == p for p in permitidos):
            return False
    if re.search(r"\bSC-\d{8}", asunto) or asunto.startswith("[Cotizador]"):
        return False  # respuestas de proveedores a nuestras solicitudes (las sigue seguimiento.py)
    texto = _norm(f"{asunto}\n{cuerpo}\n{' '.join(adjuntos)}")
    return any(_norm(p) in texto for p in b.get("palabras", ["cotiz"]))


def ya_recibido(message_id: str) -> bool:
    if not RECIBIDOS.exists():
        return False
    with open(RECIBIDOS, encoding="utf-8", newline="") as f:
        return any(r["message_id"] == message_id and r["estado"] != "error" for r in csv.DictReader(f))


def anotar_recibido(fila: dict) -> None:
    nuevo = not RECIBIDOS.exists()
    RECIBIDOS.parent.mkdir(parents=True, exist_ok=True)
    campos = ["fecha", "message_id", "de", "asunto", "propuestas", "estado"]
    with open(RECIBIDOS, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        if nuevo:
            w.writeheader()
        w.writerow({k: fila.get(k, "") for k in campos})


def conectar_imap() -> imaplib.IMAP4_SSL:
    usuario, clave = os.environ.get("SMTP_USUARIO"), os.environ.get("SMTP_CLAVE")
    if not usuario or not clave:
        raise RuntimeError("Faltan SMTP_USUARIO y SMTP_CLAVE (ver: python bandeja.py -h)")
    m = imaplib.IMAP4_SSL(os.environ.get("IMAP_SERVIDOR", "imap.gmail.com"), int(os.environ.get("IMAP_PUERTO", "993")))
    try:
        m.login(usuario, clave)
    except imaplib.IMAP4.error:
        raise RuntimeError("El correo rechazó el usuario o la clave. En Gmail usa una contraseña de aplicación "
                           "y activa IMAP en Configuración > Reenvío y correo POP/IMAP.")
    return m


def solicitudes_nuevas(cfg: dict) -> list[dict]:
    """Busca en la bandeja de entrada correos recientes que parezcan solicitudes de cotización.
    No los marca como leídos (usa BODY.PEEK)."""
    propio = _norm(os.environ.get("SMTP_USUARIO", ""))
    desde = (date.today() - timedelta(days=cfg.get("bandeja", {}).get("dias_atras", 7))).strftime("%d-%b-%Y")
    m = conectar_imap()
    try:
        m.select("INBOX", readonly=True)
        _, datos = m.search(None, "SINCE", desde)
        nuevas = []
        for num in (datos[0] or b"").split():
            _, partes = m.fetch(num, "(BODY.PEEK[])")
            crudo = next((p[1] for p in partes if isinstance(p, tuple)), None)
            if not crudo:
                continue
            msg = email.message_from_bytes(crudo)
            nombre, de = parseaddr(_dec(msg.get("From")))
            mid = (msg.get("Message-ID") or "").strip() or "sin-id-" + hashlib.sha1(crudo).hexdigest()[:16]
            if not de or _norm(de) == propio or ya_recibido(mid):
                continue
            asunto = _dec(msg.get("Subject"))
            adj = [_dec(p.get_filename()) for p in msg.walk() if p.get_filename()]
            cuerpo = _texto(msg)
            if es_solicitud(cfg, de, asunto, cuerpo, adj):
                nuevas.append({"msg": msg, "de": de, "nombre": nombre, "asunto": asunto, "message_id": mid,
                               "cuerpo": cuerpo, "adjuntos": adj, "fecha": _dec(msg.get("Date"))})
        return nuevas
    finally:
        try:
            m.logout()
        except Exception:
            pass


def preparar(sol: dict) -> tuple[str, dict]:
    """Guarda el correo y sus adjuntos en correos/entrada/ y arma el texto para el agente."""
    from agente import leer_solicitud
    carpeta = ENTRADA / (datetime.now().strftime("%Y%m%d-%H%M%S-") + hashlib.sha1(sol["message_id"].encode()).hexdigest()[:6])
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "correo.txt").write_text(f"De: {sol['nombre']} <{sol['de']}>\nAsunto: {sol['asunto']}\n"
                                        f"Fecha: {sol['fecha']}\n\n{sol['cuerpo']}", encoding="utf-8")
    partes = [f"Correo de {sol['nombre'] or sol['de']} ({sol['de']})\nAsunto: {sol['asunto']}\n\n{sol['cuerpo'][:20000]}"]
    for p in sol["msg"].walk():
        nombre = p.get_filename()
        if not nombre:
            continue
        nombre = Path(_dec(nombre)).name or "adjunto"
        destino = carpeta / re.sub(r"[^\w.\- ]", "_", nombre)
        destino.write_bytes(p.get_payload(decode=True) or b"")
        if destino.suffix.lower() in ADJUNTOS_OK:
            try:
                partes.append(f"\n--- Adjunto {nombre} ---\n{leer_solicitud(destino)[:40000]}")
            except Exception as e:
                partes.append(f"\n--- Adjunto {nombre}: no se pudo leer ({e}) ---")
        else:
            partes.append(f"\n--- Adjunto {nombre}: formato no soportado, revisarlo a mano ---")
    refs = " ".join(x for x in [(sol["msg"].get("References") or "").strip(), sol["message_id"]] if x)
    origen = {"de": sol["de"], "nombre": sol["nombre"], "asunto": sol["asunto"], "message_id": sol["message_id"],
              "references": refs[-900:], "fecha": sol["fecha"], "carpeta": str(carpeta.relative_to(BASE)),
              "cc": [a for _, a in getaddresses([_dec(sol["msg"].get("Cc"))]) if a]}
    return "\n".join(partes), origen


def procesar_solicitud(sol: dict) -> list[dict]:
    import agente
    import herramientas
    texto, origen = preparar(sol)
    herramientas.ORIGEN = origen
    try:
        _, _, archivos = agente.procesar(texto, titulo=f"Correo: {sol['asunto']}", abrir=False)
    finally:
        herramientas.ORIGEN = None
    return archivos


def revisar(cfg: dict, solo_ver: bool = False) -> None:
    if not _bloqueo.acquire(blocking=False):
        return
    ESTADO["revisando"] = True
    try:
        nuevas = solicitudes_nuevas(cfg)
        ESTADO["ultimo"] = datetime.now().strftime("%H:%M")
        ESTADO["mensaje"] = f"{len(nuevas)} solicitud(es) nueva(s)" if nuevas else "Sin solicitudes nuevas"
        print(f"[{ESTADO['ultimo']}] {ESTADO['mensaje']}")
        for s in nuevas:
            print(f"  · {s['de']} — {s['asunto']}" + (f" ({len(s['adjuntos'])} adjunto/s)" if s["adjuntos"] else ""))
        if solo_ver:
            return
        for s in nuevas:
            print(f"\nProcesando: {s['asunto']}")
            fila = {"fecha": datetime.now().strftime("%Y-%m-%d %H:%M"), "message_id": s["message_id"],
                    "de": s["de"], "asunto": s["asunto"]}
            try:
                arch = procesar_solicitud(s)
                fila |= {"propuestas": " ".join(Path(a["json"]).stem for a in arch),
                         "estado": "propuesta" if arch else "sin_propuesta"}
            except Exception as e:  # una solicitud con problemas no detiene las demás
                print(f"  Error: {e}")
                fila |= {"estado": "error"}
            anotar_recibido(fila)
    except Exception as e:
        ESTADO["mensaje"] = f"No se pudo revisar el correo: {e}"
        print(ESTADO["mensaje"])
    finally:
        ESTADO["revisando"] = False
        _bloqueo.release()


# ---------- enviar la propuesta al cliente ----------

def conectar_smtp() -> smtplib.SMTP:
    import pedir_cotizaciones
    try:
        return pedir_cotizaciones.conectar()
    except SystemExit as e:
        raise RuntimeError(str(e))


def armar_respuesta(prop: dict, para: str, asunto: str, cuerpo: str, de: str) -> EmailMessage:
    r = prop.get("remitente") or {}
    msg = EmailMessage()
    msg["From"] = formataddr((r.get("nombre") or prop.get("empresa") or "", de))
    msg["To"] = para
    o = prop.get("origen") or {}
    cc = [c for c in o.get("cc", []) if CORREO_RE.match(c) and c.lower() not in (para.lower(), de.lower())]
    if cc:
        msg["Cc"] = ", ".join(cc)
    if r.get("correo") and CORREO_RE.match(r["correo"]) and r["correo"].lower() != de.lower():
        msg["Reply-To"] = r["correo"]
    msg["Subject"] = asunto
    msg["Message-ID"] = make_msgid(domain=de.rsplit("@", 1)[-1])
    if o.get("message_id") and not o["message_id"].startswith("sin-id-"):
        msg["In-Reply-To"] = o["message_id"]
        msg["References"] = o.get("references") or o["message_id"]
    msg.set_content(cuerpo)
    return msg


def enviar(datos: dict) -> dict:
    pid = str(datos.get("id", ""))
    if not ID_RE.match(pid):
        raise ValueError("Propuesta no válida")
    ruta = motor.SALIDA / f"{pid}.json"
    if not ruta.exists():
        raise ValueError("No existe la propuesta")
    para = str(datos.get("para", "")).strip()
    asunto = str(datos.get("asunto", "")).strip().replace("\n", " ")[:250]
    cuerpo = str(datos.get("cuerpo", "")).strip()
    if not CORREO_RE.match(para):
        raise ValueError("El correo del cliente no es válido")
    if not asunto or not cuerpo:
        raise ValueError("Falta el asunto o el texto")
    prop = json.loads(ruta.read_text(encoding="utf-8"))
    previas = prop.get("envios", [])
    if previas and not datos.get("reenviar"):
        raise ValueError(f"Ya se envió el {previas[-1]['fecha']} a {previas[-1]['para']}")
    de = os.environ.get("SMTP_USUARIO", "")
    msg = armar_respuesta(prop, para, asunto, cuerpo, de)
    s = conectar_smtp()
    try:
        s.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        raise RuntimeError("El correo rechazó el usuario o la clave (usa una contraseña de aplicación)")
    finally:
        try:
            s.quit()
        except Exception:
            pass
    envio = {"fecha": datetime.now().strftime("%d-%m-%Y %H:%M"), "para": para, "asunto": asunto,
             "message_id": msg["Message-ID"], "total": datos.get("total")}
    prop["envios"] = previas + [envio]
    ruta.write_text(json.dumps(prop, ensure_ascii=False, indent=2), encoding="utf-8")
    COPIAS.mkdir(parents=True, exist_ok=True)
    (COPIAS / f"{pid}-{datetime.now():%Y%m%d-%H%M%S}.eml").write_bytes(bytes(msg))
    nuevo = not ENVIADOS.exists()
    with open(ENVIADOS, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(["fecha", "propuesta", "cliente", "para", "asunto", "total"])
        w.writerow([envio["fecha"], pid, (prop.get("solicitud") or {}).get("cliente", ""), para, asunto, datos.get("total", "")])
    return envio


# ---------- servidor local (solo en este computador) ----------

def propuestas() -> list[dict]:
    lista = []
    for f in sorted(motor.SALIDA.glob("PROP-*.json"), reverse=True):
        try:
            lista.append(json.loads(f.read_text(encoding="utf-8")))
        except Exception:
            continue
    return lista


def _clp(n) -> str:
    return "$" + f"{int(n or 0):,}".replace(",", ".")


def pagina_bandeja() -> str:
    e = html.escape
    filas = []
    for p in propuestas():
        s, o, env = p.get("solicitud") or {}, p.get("origen") or {}, p.get("envios") or []
        t = p.get("totales_sugeridos") or {}
        estado = (f'<span class="ok">Enviada {e(env[-1]["fecha"])}</span>' if env
                  else '<span class="pend">Por revisar</span>')
        filas.append(f"""<tr><td>{estado}</td><td><b>{e(str(s.get('cliente') or o.get('nombre') or '—'))}</b>
<small>{e(o.get('de', 'Creada a mano'))}</small></td><td>{e(o.get('asunto') or str(s.get('referencia') or ''))}
<small>{e(p['id'])} · {e(p.get('fecha', ''))}</small></td><td class="n">{len(p.get('items', []))}</td>
<td class="n">{_clp(t.get('venta_total'))}</td><td class="acc"><a href="/p/{e(p['id'])}-mision.html">Misión</a>
<a href="/p/{e(p['id'])}.html">Clásico</a></td></tr>""")
    cuerpo = "".join(filas) or '<tr><td colspan="6">Aún no hay propuestas.</td></tr>'
    est = "Revisando el correo…" if ESTADO["revisando"] else (
        f"Última revisión {ESTADO['ultimo']}: {ESTADO['mensaje']}" if ESTADO["ultimo"] else ESTADO["mensaje"])
    return f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Bandeja de cotizaciones</title>
<style>
:root{{--bg:#f6f5f2;--card:#fff;--ink:#1d1d1b;--mut:#62615c;--line:#dedcd5;--ac:#c2410c;--ok:#15803d}}
*{{box-sizing:border-box}}body{{margin:0;font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;background:var(--bg);color:var(--ink)}}
main{{max-width:1100px;margin:0 auto;padding:24px 16px}}h1{{font-size:24px;margin:0 0 4px}}
.top{{display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-bottom:16px}}
.st{{color:var(--mut)}}button{{font:inherit;font-weight:600;border:0;border-radius:8px;background:var(--ac);color:#fff;padding:10px 16px;min-height:44px;cursor:pointer}}
button:disabled{{opacity:.6}}table{{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden}}
th,td{{text-align:left;padding:12px;border-bottom:1px solid var(--line);vertical-align:top}}th{{font-size:14px;color:var(--mut);font-weight:600}}
td small{{display:block;color:var(--mut);font-size:13px}}.n{{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}}
.acc a{{display:inline-block;margin:0 8px 4px 0;color:var(--ac);font-weight:600;padding:6px 0}}
.ok{{color:var(--ok);font-weight:600}}.pend{{color:var(--ac);font-weight:600}}
@media(max-width:700px){{thead{{display:none}}tr{{display:grid;grid-template-columns:minmax(0,1fr) auto;padding:8px 0;border-bottom:1px solid var(--line)}}
td{{border:0;padding:4px 12px}}td:nth-child(2),td:nth-child(3){{grid-column:1/-1}}td.n:nth-child(4){{display:none}}}}
</style></head><body><main><div class="top"><div><h1>Bandeja de cotizaciones</h1>
<div class="st" id="st" role="status">{e(est)}</div></div>
<button id="rev" type="button"{' disabled' if ESTADO['revisando'] else ''}>Revisar correo ahora</button></div>
<table><thead><tr><th>Estado</th><th>Cliente</th><th>Solicitud</th><th class="n">Ítems</th><th class="n">Total sugerido</th><th>Abrir</th></tr></thead>
<tbody>{cuerpo}</tbody></table></main>
<script>
const T={json.dumps(TOKEN)};
document.getElementById('rev').onclick=async e=>{{e.target.disabled=true;document.getElementById('st').textContent='Revisando el correo… (el agente puede tardar unos minutos por solicitud)';
 await fetch('/revisar',{{method:'POST',headers:{{'X-Token':T}}}});setTimeout(()=>location.reload(),4000);}};
{'setTimeout(()=>location.reload(),8000);' if ESTADO['revisando'] else ''}
</script></body></html>"""


TOKEN = secrets.token_urlsafe(24)


class Manejador(BaseHTTPRequestHandler):
    cfg: dict = {}

    def log_message(self, *a):
        pass

    def _resp(self, codigo: int, cuerpo: str | bytes, tipo: str = "text/html; charset=utf-8") -> None:
        datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(datos)

    def _local(self) -> bool:
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def do_GET(self):
        if not self._local():
            return self._resp(403, "Prohibido")
        if self.path in ("/", "/index.html"):
            return self._resp(200, pagina_bandeja())
        m = re.match(r"^/p/(PROP-\d{8}-\d{6})(-mision)?\.html$", self.path)
        if m:
            f = motor.SALIDA / f"{m.group(1)}{m.group(2) or ''}.html"
            js = motor.SALIDA / f"{m.group(1)}.json"
            if f.exists() and js.exists():
                prop = json.loads(js.read_text(encoding="utf-8"))
                env = {"token": TOKEN, "envios": prop.get("envios", []), "origen": prop.get("origen")}
                inyectar = "<script>window.ENVIO=" + json.dumps(env, ensure_ascii=False).replace("</", "<\\/") + ";</script>"
                pagina = f.read_text(encoding="utf-8").replace("</head>", inyectar + "</head>", 1)
                return self._resp(200, pagina)
        return self._resp(404, "No encontrado")

    def do_POST(self):
        if not self._local() or not secrets.compare_digest(self.headers.get("X-Token", ""), TOKEN):
            return self._resp(403, json.dumps({"error": "No autorizado"}), "application/json")
        if self.path == "/revisar":
            threading.Thread(target=revisar, args=(self.cfg,), daemon=True).start()
            return self._resp(200, json.dumps({"ok": True}), "application/json")
        if self.path == "/enviar":
            try:
                largo = min(int(self.headers.get("Content-Length", "0")), 200_000)
                envio = enviar(json.loads(self.rfile.read(largo) or b"{}"))
                return self._resp(200, json.dumps({"ok": True, "envio": envio}, ensure_ascii=False), "application/json")
            except (ValueError, RuntimeError, OSError, smtplib.SMTPException) as e:
                return self._resp(400, json.dumps({"error": str(e)}, ensure_ascii=False), "application/json")
        return self._resp(404, json.dumps({"error": "No encontrado"}), "application/json")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--solo-ver", action="store_true", help="Solo listar las solicitudes nuevas del correo")
    ap.add_argument("--sin-revisar", action="store_true", help="No leer el correo; solo abrir la bandeja")
    ap.add_argument("--no-abrir", action="store_true", help="No abrir el navegador")
    args = ap.parse_args()
    cfg = motor.cargar_config()
    b = cfg.get("bandeja", {})
    if args.solo_ver:
        revisar(cfg, solo_ver=True)
        return
    Manejador.cfg = cfg
    puerto = int(b.get("puerto", 8765))
    srv = ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
    url = f"http://127.0.0.1:{puerto}/"
    print(f"Bandeja abierta en {url}  (Ctrl+C para salir)")
    if not args.sin_revisar:
        cada = max(int(b.get("revisar_cada_min", 10)), 1) * 60

        def ciclo():
            while True:
                revisar(cfg)
                time.sleep(cada)
        threading.Thread(target=ciclo, daemon=True).start()
    if not args.no_abrir:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nBandeja cerrada.")


if __name__ == "__main__":
    main()
