"""Genera una página HTML local para enviar el comunicado de Chacana Emprende
por correo y WhatsApp, uno por uno, con nombre y folio personalizados.

Uso: python3 generar_envios.py inscritos.csv salida.html
La salida contiene datos personales: no la subas al repositorio ni la publiques.
"""
import csv, json, re, sys, html

def tel(t):
    d = re.sub(r"\D", "", t or "")
    if len(d) == 9 and d.startswith("9"):
        d = "56" + d
    return d if len(d) == 11 and d.startswith("569") else ""

src, out = sys.argv[1], sys.argv[2]
rows = list(csv.DictReader(open(src, encoding="utf-8-sig"), delimiter=";"))
people = [{
    "nombre": r["Nombre"].strip().split(" ")[0].capitalize(),
    "completo": f'{r["Nombre"].strip()} {r["Apellidos"].strip()}',
    "folio": r["Folio"].strip(),
    "correo": r["Correo"].strip(),
    "tel": tel(r["Teléfono"]),
    "telraw": r["Teléfono"].strip(),
} for r in rows]

PAGE = r"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Envíos Chacana Emprende</title><style>
body{font-family:system-ui,sans-serif;max-width:1000px;margin:24px auto;padding:0 16px;color:#222}
fieldset{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:8px;border:1px solid #ccc;border-radius:8px;padding:12px}
label{font-size:13px;display:flex;flex-direction:column;gap:2px}input,textarea{font:inherit;padding:6px}
table{width:100%;border-collapse:collapse;margin-top:16px;font-size:14px}td,th{border-bottom:1px solid #eee;padding:6px;text-align:left}
a.b,button{display:inline-block;padding:5px 10px;border-radius:6px;text-decoration:none;color:#fff;border:0;cursor:pointer;font-size:13px}
.w{background:#1f9d55}.m{background:#2b6cb0}.g{background:#555}.done{opacity:.4}.warn{color:#b7791f}
pre{white-space:pre-wrap;background:#f6f6f6;padding:10px;border-radius:8px;font-size:13px}
</style></head><body>
<h1>Envíos — Chacana Emprende</h1>
<p>Completa los datos: los mensajes se arman solos para cada inscrito. Los datos se guardan solo en este navegador.</p>
<fieldset id="f">
<label>Fecha<input data-k="FECHA" placeholder="sábado 21 de noviembre"></label>
<label>Hora inicio<input data-k="HORA_INICIO" placeholder="09:30"></label>
<label>Hora término<input data-k="HORA_TERMINO" placeholder="18:00"></label>
<label>Lugar<input data-k="LUGAR"></label>
<label>Dirección<input data-k="DIRECCION"></label>
<label>Comuna<input data-k="COMUNA" placeholder="Copiapó"></label>
<label>Minutos antes para acreditarse<input data-k="MIN" placeholder="30"></label>
<label>Link acreditación (opcional)<input data-k="LINK"></label>
<label>Correo de contacto<input data-k="CORREO"></label>
<label>WhatsApp de contacto<input data-k="TEL"></label>
<label>Firma (nombre / cargo)<input data-k="FIRMA"></label>
<label>Instagram<input data-k="IG" placeholder="@chacanaemprende"></label>
<label style="grid-column:1/-1">Programa (2–3 líneas)<textarea data-k="PROGRAMA" rows="2"></textarea></label>
</fieldset>
<p><label style="flex-direction:row;gap:12px;align-items:center">Mensaje:
<select id="tipo"><option value="conf">Confirmación</option><option value="rec">Recordatorio (día antes)</option></select></label></p>
<h3>Vista previa</h3><pre id="pv"></pre>
<p><button class="g" id="cco">Copiar todos los correos (para CCO)</button> <span id="st"></span></p>
<table><thead><tr><th>#</th><th>Nombre</th><th>Folio</th><th>Enviar</th></tr></thead><tbody id="tb"></tbody></table>
<script>
const P=__DATA__;
const f=[...document.querySelectorAll('[data-k]')], S=JSON.parse(localStorage.ch||'{}'), sent=JSON.parse(localStorage.chs||'{}');
f.forEach(i=>{i.value=S[i.dataset.k]||'';i.oninput=()=>{S[i.dataset.k]=i.value;localStorage.ch=JSON.stringify(S);draw()}});
tipo.onchange=draw;
const v=k=>S[k]&&S[k].trim()?S[k].trim():'['+k+']';
function wsp(p){if(tipo.value==='rec')return `Hola ${p.nombre} 🌟 ¡Mañana es *Chacana Emprende*!
📍 ${v('LUGAR')}, ${v('DIRECCION')} · 🕘 ${v('HORA_INICIO')}
Trae tu carnet y tu folio *${p.folio}* para acreditarte rápido. ¡Nos vemos!`;
return `Hola ${p.nombre} 👋 Te escribe el equipo de *Chacana Emprende*.

Tu inscripción está confirmada ✅ (folio *${p.folio}*).

📅 ${v('FECHA')} · 🕘 ${v('HORA_INICIO')}
📍 ${v('LUGAR')}, ${v('DIRECCION')}, ${v('COMUNA')}

Recuerda *acreditarte*: llega ${v('MIN')} min antes con tu carnet y tu folio.${S.LINK?' O acredítate aquí: '+S.LINK:''}

Si no puedes asistir, respóndenos para liberar tu cupo 🙏
¡Te esperamos!`}
function asunto(p){return tipo.value==='rec'?'⏰ Mañana es Chacana Emprende — tu folio '+p.folio:'✅ Tu inscripción a Chacana Emprende está confirmada — '+p.folio}
function correo(p){if(tipo.value==='rec')return `Hola ${p.nombre}:

¡Mañana es Chacana Emprende! Te esperamos el ${v('FECHA')} a las ${v('HORA_INICIO')} en ${v('LUGAR')}, ${v('DIRECCION')}, ${v('COMUNA')}.

Llega ${v('MIN')} minutos antes con tu cédula de identidad y tu folio ${p.folio} para acreditarte.

¡Nos vemos!
${v('FIRMA')}
Equipo Chacana Emprende`;
return `Hola ${p.nombre}:

¡Gracias por inscribirte en Chacana Emprende! Nos alegra contar contigo en este espacio de formación para emprendedoras y emprendedores de Atacama.

Te dejamos los datos para que te organices:

- Fecha: ${v('FECHA')}
- Hora: ${v('HORA_INICIO')} – ${v('HORA_TERMINO')}
- Lugar: ${v('LUGAR')}, ${v('DIRECCION')}, ${v('COMUNA')}
- Tu folio de inscripción: ${p.folio}

¿Qué viviremos?
${v('PROGRAMA')}

Importante: acreditación
Para participar debes acreditarte. Te recomendamos llegar ${v('MIN')} minutos antes con tu cédula de identidad y tu folio ${p.folio} (puede ser en el celular).${S.LINK?' También puedes acreditarte desde ya en '+S.LINK+'.':''}

Si ya no puedes asistir, avísanos respondiendo este correo para liberar tu cupo a otra persona emprendedora.

¿Dudas? Escríbenos a ${v('CORREO')} o al WhatsApp ${v('TEL')}.

¡Nos vemos en Chacana Emprende!

${v('FIRMA')}
Equipo Chacana Emprende
Instagram: ${v('IG')}`}
function mark(k){sent[k]=1;localStorage.chs=JSON.stringify(sent);draw()}
function draw(){const p0=P[0];pv.textContent='— WhatsApp —\n'+wsp(p0)+'\n\n— Correo —\nAsunto: '+asunto(p0)+'\n\n'+correo(p0);
const faltan=f.filter(i=>!i.value.trim()&&i.dataset.k!=='LINK').length;
st.innerHTML=faltan?`<span class="warn">Faltan ${faltan} campos: los mensajes aún llevan [CORCHETES].</span>`:'';
tb.innerHTML=P.map((p,i)=>{const kw=tipo.value+'w'+p.folio,km=tipo.value+'m'+p.folio;
const w=p.tel?`<a class="b w ${sent[kw]?'done':''}" target="_blank" href="https://wa.me/${p.tel}?text=${encodeURIComponent(wsp(p))}" onclick="mark('${kw}')">WhatsApp</a>`:`<span class="warn">Teléfono inválido (${p.telraw})</span>`;
const m=`<a class="b m ${sent[km]?'done':''}" href="mailto:${p.correo}?subject=${encodeURIComponent(asunto(p))}&body=${encodeURIComponent(correo(p))}" onclick="mark('${km}')">Correo</a>`;
return `<tr><td>${i+1}</td><td>${p.completo}</td><td>${p.folio}</td><td>${w} ${m}</td></tr>`}).join('')}
cco.onclick=()=>{navigator.clipboard.writeText([...new Set(P.map(p=>p.correo).filter(Boolean))].join(', '));cco.textContent='¡Copiados!'};
draw();
</script></body></html>"""
# Escape "</" so data cannot close the script tag
data = json.dumps(people, ensure_ascii=False).replace("</", "<\\/")
open(out, "w", encoding="utf-8").write(PAGE.replace("__DATA__", data))
bad = [p for p in people if not p["tel"]]
print(f"{len(people)} inscritos; {len(bad)} con teléfono inválido para WhatsApp")
for p in bad: print(" -", p["folio"], repr(p["telraw"]))
