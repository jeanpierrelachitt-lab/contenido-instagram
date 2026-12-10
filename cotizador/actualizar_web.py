"""Copia catalogo.json dentro de web/index.html (la página no puede leer archivos externos).

Ejecútalo cada vez que cambies precios o productos:
    python actualizar_web.py
"""

import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent
html_path = BASE / "web" / "index.html"
catalogo = json.loads((BASE / "catalogo.json").read_text(encoding="utf-8"))
datos = json.dumps(catalogo, ensure_ascii=False, indent=1).replace("</", "<\\/")

html = html_path.read_text(encoding="utf-8")
html, n = re.subn(
    r'(<script id="catalogo" type="application/json">).*?(</script>)',
    lambda m: f"{m.group(1)}\n{datos}\n{m.group(2)}",
    html,
    count=1,
    flags=re.S,
)
if n != 1:
    raise SystemExit("No encontré el bloque del catálogo en web/index.html")
html_path.write_text(html, encoding="utf-8")
print(f"Catálogo ({len(catalogo['productos'])} productos) copiado en {html_path.relative_to(BASE)}")
