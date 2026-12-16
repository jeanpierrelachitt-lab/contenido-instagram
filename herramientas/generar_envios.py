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
<label>Firma (nombre / cargo)<input data-k="FIRMA"></label>
</fieldset>
<h3>Vista previa</h3><pre id="pv"></pre>
<p><button class="g" id="cco">Copiar todos los correos (para CCO)</button> <span id="st"></span></p>
<table><thead><tr><th>#</th><th>Nombre</th><th>Folio</th><th>Enviar</th></tr></thead><tbody id="tb"></tbody></table>
<script>
const P=__DATA__;
const f=[...document.querySelectorAll('[data-k]')], S=JSON.parse(localStorage.ch||'{}'), sent=JSON.parse(localStorage.chs||'{}');
f.forEach(i=>{i.value=S[i.dataset.k]||'';i.oninput=()=>{S[i.dataset.k]=i.value;localStorage.ch=JSON.stringify(S);draw()}});
const v=k=>S[k]&&S[k].trim()?S[k].trim():'['+k+']';
function wsp(p){return `Hola ${p.nombre} 👋 Te escribimos desde *Chacana Emprende*.

Solo queríamos decirte *GRACIAS* 💛 por ser parte de Chacana Emprende 2026.

Fuimos *121 emprendedoras y emprendedores* de Copiapó, Vallenar, Chañaral, Caldera, Huasco y más comunas, compartiendo ideas, aprendizajes y redes. Tu presencia hizo la diferencia 🙌

Y esto recién comienza: *ya estamos preparando Chacana Emprende 2027* 🌱${S.LINK?'\n\n¿Qué te gustaría aprender o vivir el próximo año? Cuéntanos en 1 minuto 👉 '+S.LINK:'\n\n¿Qué te gustaría aprender o vivir el próximo año? Respóndenos este mensaje, ¡te leemos!'}

Síguenos en ${v('IG')} para ser de los primeros en enterarte.

¡Seguimos emprendiendo juntos! 🚀`}
function asunto(p){return p.nombre+', gracias por ser parte de Chacana Emprende 2026 💛'}
function correo(p){return `Hola ${p.nombre}:

Gracias. Así, en simple y de corazón: gracias por ser parte de Chacana Emprende 2026.

Este año nos reunimos 121 emprendedoras, emprendedores, empresas e instituciones de Copiapó, Vallenar, Chañaral, Caldera, Huasco, Diego de Almagro, Tierra Amarilla y otras comunas. Fue un encuentro diverso y con raíces: casi la mitad de quienes participaron pertenece a pueblos originarios —diaguita, colla, aymara, mapuche, chango y quechua—, y eso le da a Chacana Emprende su identidad más profunda.

Como la chacana, que une caminos y conecta mundos, este espacio fue posible porque cada persona trajo su experiencia, sus preguntas y sus ganas de crecer. Tu participación fue parte esencial de eso.

Ya estamos pensando en 2027

Chacana Emprende 2027 ya está en marcha, y queremos construirlo contigo. Queremos saber qué te sirvió, qué mejorarías y qué te gustaría aprender el próximo año.
${S.LINK?'\n👉 Cuéntanos en este breve formulario (toma 1 minuto): '+S.LINK+'\n':'\nRespóndenos este correo con tus ideas: leemos cada mensaje.\n'}
Mientras tanto, mantengámonos en contacto:
• Síguenos en Instagram ${v('IG')} para enterarte primero de las fechas, convocatorias y novedades.
• Comparte tus fotos del encuentro etiquetándonos: nos encanta ver a nuestra comunidad crecer.
• ¿Dudas o propuestas? Escríbenos a ${v('CORREO')}.

Gracias por emprender, por creer en tu territorio y por caminar con nosotros.

¡Nos vemos en 2027!

Con cariño,
${v('FIRMA')}
Equipo Chacana Emprende`}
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
