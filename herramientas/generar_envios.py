"""Genera una página HTML local para enviar el agradecimiento de Chacana Emprende
por correo y WhatsApp, uno por uno, con nombre y folio personalizados.

Uso: python3 generar_envios.py inscritos.csv salida.html [--solo-acreditados]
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
if "--solo-acreditados" in sys.argv:
    rows = [r for r in rows if r.get("Acreditado", "").strip().lower() in ("sí", "si")]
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
<p>Completa los datos: el mensaje de agradecimiento se arma solo para cada inscrito. Los datos se guardan solo en este navegador.</p>
<fieldset id="f">
<label>Link encuesta / ideas para 2027 (opcional)<input data-k="LINK"></label>
<label>Instagram<input data-k="IG" placeholder="@chacanaemprende"></label>
<label>Correo de contacto<input data-k="CORREO"></label>
<label>Firma (nombre / cargo)<input data-k="FIRMA" placeholder="Jean Pierre Lachitt Fritis, Director Ejecutivo"></label>
</fieldset>
<h3>Vista previa</h3><pre id="pv"></pre>
<p><button class="g" id="cco">Copiar todos los correos (para CCO)</button> <span id="st"></span></p>
<table><thead><tr><th>#</th><th>Nombre</th><th>Folio</th><th>Enviar</th></tr></thead><tbody id="tb"></tbody></table>
<script>
const P=__DATA__;
const f=[...document.querySelectorAll('[data-k]')], S=JSON.parse(localStorage.ch||'{}'), sent=JSON.parse(localStorage.chs||'{}');
f.forEach(i=>{i.value=S[i.dataset.k]||'';i.oninput=()=>{S[i.dataset.k]=i.value;localStorage.ch=JSON.stringify(S);draw()}});
const v=k=>S[k]&&S[k].trim()?S[k].trim():'['+k+']';
const NOTA='https://www.atacamanoticias.cl/2026/11/25/copiapo-mas-de-150-asistentes-consolidan-a-chacana-emprende-como-un-gran-polo-de-innovacion-y-emprendimiento-indigena/';
function wsp(p){return `Hola ${p.nombre} 👋 Te escribimos desde *Fundación Atacamita*.

¡*GRACIAS* 💛 por ser parte del *Encuentro Regional Chacana Emprende Atacama 2026*!

Fuimos *más de 150 personas* en el Hotel Antay de Copiapó: emprendedores indígenas, comunidades, empresas, autoridades y delegaciones de Australia, Argentina, Perú y Bolivia, *conectando territorios y fortaleciendo comunidades* 🌄

Tu presencia hizo posible este encuentro 🙌

📰 Revive lo que logramos juntos: ${NOTA}

Y esto recién comienza: *ya estamos preparando Chacana Emprende 2027* 🌱${S.LINK?'\n¿Qué te gustaría vivir el próximo año? Cuéntanos en 1 minuto 👉 '+S.LINK:'\n¿Qué te gustaría vivir el próximo año? Respóndenos este mensaje, ¡te leemos!'}

Síguenos en ${v('IG')} para enterarte primero.
¡Seguimos emprendiendo juntos! 🚀`}
function asunto(p){return p.nombre+', gracias por ser parte de Chacana Emprende Atacama 2026 💛'}
function correo(p){return `Hola ${p.nombre}:

Desde Fundación Atacamita queremos darte las gracias, de corazón, por ser parte del Encuentro Regional Chacana Emprende Atacama 2026.

Bajo el lema "Conectando territorios, fortaleciendo comunidades", nos reunimos más de 150 personas en el Hotel Antay de Copiapó: emprendedoras y emprendedores indígenas, comunidades, empresas, la industria minera, autoridades regionales, Corfo, gremios y delegaciones internacionales de Australia, Argentina, Perú y Bolivia.

Juntos vivimos paneles de expertos, un panel de mujeres líderes y espacios de networking pensados para abrir oportunidades reales de negocio, inversión y encadenamiento comercial. Y, sobre todo, reactivamos una historia de cooperación e intercambio entre los pueblos de la cordillera que existe desde hace más de 11.000 años, proyectándola hacia la innovación, la minería del futuro y la sostenibilidad.

Nada de esto habría sido posible sin ti. Tu participación, tus preguntas y tus conversaciones fueron el corazón del encuentro.

📰 Revive lo que logramos juntos en la nota de Atacama Noticias:
${NOTA}

Ya estamos pensando en 2027

Chacana Emprende 2027 ya está en marcha, y queremos construirlo contigo: con más oportunidades, más conexiones y más emprendimiento con identidad.
${S.LINK?'\n👉 Cuéntanos qué te sirvió y qué te gustaría vivir el próximo año (toma 1 minuto): '+S.LINK+'\n':'\nRespóndenos este correo con tus ideas para 2027: leemos cada mensaje.\n'}
Mantengámonos en contacto:
• Síguenos en Instagram ${v('IG')} para enterarte primero de fechas y convocatorias.
• Comparte tus fotos del encuentro y etiquétanos.
• ¿Dudas o propuestas? Escríbenos a ${v('CORREO')}.

Agradecemos también al Gobierno Regional de Atacama y al Consejo Regional, cuyo apoyo hizo posible esta iniciativa.

Gracias por emprender, por creer en tu territorio y por caminar con nosotros.

¡Nos vemos en 2027!

Con cariño,
${v('FIRMA')}
Fundación Atacamita · Chacana Emprende`}
function mark(k){sent[k]=1;localStorage.chs=JSON.stringify(sent);draw()}
function draw(){const p0=P[0];pv.textContent='— WhatsApp —\n'+wsp(p0)+'\n\n— Correo —\nAsunto: '+asunto(p0)+'\n\n'+correo(p0);
const faltan=f.filter(i=>!i.value.trim()&&i.dataset.k!=='LINK').length;
st.innerHTML=faltan?`<span class="warn">Faltan ${faltan} campos: los mensajes aún llevan [CORCHETES].</span>`:'';
tb.innerHTML=P.map((p,i)=>{const kw='w'+p.folio,km='m'+p.folio;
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
