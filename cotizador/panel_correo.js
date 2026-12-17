// Correo al cliente: lo inserta motor.py en ambos paneles. Usa P, S, op, vale, tot, clp y $ del panel.
const CKEY = 'correo-' + P.id;
const ENV = window.ENVIO || null, ORI = (ENV && ENV.origen) || P.origen || null;  // ENVIO: lo inyecta bandeja.py
const R0 = P.remitente || {}, CO = P.condiciones || {};
let INST = {};  // índice de ítem -> valor neto de instalación por unidad que se cobra al cliente
try { const c = JSON.parse(localStorage.getItem(CKEY)) || {}; $('c-mail').value = c.mail || ''; $('c-nom').value = c.nom || ''; INST = c.inst || {}; } catch (e) {}
if (ORI && !$('c-mail').value) { $('c-mail').value = ORI.de || ''; $('c-nom').value = $('c-nom').value || ORI.nombre || ''; }
const guardarCorreo = () => { try { localStorage.setItem(CKEY, JSON.stringify({mail: $('c-mail').value, nom: $('c-nom').value, inst: INST})); } catch (e) {} };

// Opción con instalación: una fila por ítem aprobado
const instBox = document.createElement('details');
instBox.className = 'inst'; instBox.id = 'inst';
$('c-mail').closest('.climail').before(instBox);
function dibujarInst() {
  const ap = P.items.map((it, k) => [it, k]).filter(([it]) => vale(it));
  const abierto = instBox.open || Object.values(INST).some(v => v > 0);
  instBox.innerHTML = `<summary>Opción con instalación (valor neto por unidad que cobras al cliente)</summary>` +
    (ap.length ? ap.map(([it, k]) => `<label>${esc(op(it).producto)} · ${esc(it.cantidad)} ${esc(it.unidad)}
      <input inputmode="numeric" data-i="${k}" value="${INST[k] || ''}" placeholder="Sin instalación"></label>`).join('')
      : '<p>Aprueba ítems para poder agregar instalación.</p>');
  instBox.open = abierto;
}
instBox.addEventListener('input', e => { const k = e.target.dataset.i; if (k == null) return;
  const v = Number(String(e.target.value).replace(/[^0-9]/g, '')); if (v > 0) INST[k] = v; else delete INST[k]; guardarCorreo(); });
['click', 'change'].forEach(ev => document.addEventListener(ev, e => { if (!instBox.contains(e.target)) setTimeout(dibujarInst, 0); }));
dibujarInst();
$('c-mail').addEventListener('input', guardarCorreo); $('c-nom').addEventListener('input', guardarCorreo);

function correoCliente() {
  const ap = P.items.filter(vale), t = tot();
  if (!ap.length) return null;
  const n = P.id.replace('PROP', 'COT'), nom = $('c-nom').value.trim();
  const plazo = Math.max(...ap.map(i => op(i).dias_entrega || 0));
  const asunto = ORI && ORI.asunto
    ? `RE: ${ORI.asunto.replace(/^((re|rv|fw|fwd)\s*:\s*)+/i, '')} – Cotización ${n}`
    : `Cotización ${n}${S.referencia ? ' – Ref. ' + S.referencia : ''} – ${R0.empresa || P.empresa}`;
  const lineas = ap.map((i, k) => { const o = op(i);
    return `${k + 1}. ${o.producto}${o.marca_modelo ? ' (' + o.marca_modelo + ')' : ''}\n   ${i.cantidad} ${i.unidad} x ${clp(o.precio.venta_unitario_neto)} neto = ${clp(o.precio.venta_neto)}`; });
  const cond = [
    `Validez de la oferta: hasta el ${P.valida_hasta}`,
    `Plazo de entrega: ${plazo ? plazo + ' días hábiles' : 'a confirmar'} desde la recepción de la orden de compra`,
    S.lugar_entrega ? `Lugar de entrega: ${S.lugar_entrega}` : '',
    CO.forma_pago ? `Forma de pago: ${CO.forma_pago}` : '',
    CO.despacho ? `Despacho: ${CO.despacho}` : '',
    CO.garantia ? `Garantía: ${CO.garantia}` : '',
    'Valores en pesos chilenos; los precios unitarios son netos y el IVA se agrega al total',
    P.sin_oferta.length ? `No incluido en esta oferta: ${P.sin_oferta.map(s => s.descripcion).join('; ')}` : '',
  ].filter(Boolean);
  const inst = ap.map(i => [i, INST[P.items.indexOf(i)] || 0]).filter(([, v]) => v > 0);
  const instNeto = inst.reduce((a, [i, v]) => a + v * i.cantidad, 0);
  const n2 = t.neto + instNeto, iva2 = Math.round(n2 * P.iva_pct / 100);
  const totales = instNeto
    ? `OPCIÓN 1 – SIN INSTALACIÓN\nTotal neto: ${clp(t.neto)}\nIVA ${P.iva_pct}%: ${clp(t.iva)}\nTOTAL: ${clp(t.total)}\n\n` +
      `OPCIÓN 2 – CON INSTALACIÓN\n` + inst.map(([i, v]) => `Instalación ${op(i).producto}: ${i.cantidad} x ${clp(v)} neto = ${clp(v * i.cantidad)}`).join('\n') +
      `\nTotal neto (productos + instalación): ${clp(n2)}\nIVA ${P.iva_pct}%: ${clp(iva2)}\nTOTAL: ${clp(n2 + iva2)}`
    : `Total neto: ${clp(t.neto)}\nIVA ${P.iva_pct}%: ${clp(t.iva)}\nTOTAL: ${clp(t.total)}`;
  if (instNeto) cond.splice(2, 0, `Instalación (opción 2): en ${S.lugar_entrega || 'el lugar de entrega'}, coordinada con ustedes`);
  const firma = P.firma || [R0.nombre, R0.cargo, R0.empresa || P.empresa, R0.razon_social && 'Razón social: ' + R0.razon_social,
    R0.rut && 'RUT: ' + R0.rut + (R0.giro ? ' · Giro: ' + R0.giro : ''), R0.direccion_despacho && 'Dirección: ' + R0.direccion_despacho,
    R0.telefono && 'Teléfono / WhatsApp: ' + R0.telefono, R0.correo, R0.web].filter(Boolean);
  const cuerpo = `${nom ? 'Estimado/a ' + nom : 'Estimados equipo de Abastecimiento' + (S.cliente ? ' de ' + S.cliente : '')}:\n\n` +
    `Junto con saludar, y en respuesta a su solicitud${S.referencia ? ' ' + S.referencia : ''}, les hacemos llegar nuestra propuesta:\n\n` +
    lineas.join('\n') + '\n\n' + totales + '\n\n' + (instNeto ? 'Por favor indicarnos qué opción prefieren.\n\n' : '') +
    'Condiciones comerciales:\n' + cond.map(c => '- ' + c).join('\n') +
    '\n\nQuedamos atentos a cualquier consulta y a su orden de compra.\n\nSaludos cordiales,\n' + firma.join('\n');
  return {asunto, cuerpo, para: $('c-mail').value.trim(), total: instNeto ? `${clp(t.total)} / ${clp(n2 + iva2)}` : clp(t.total)};
}
$('b-mail').addEventListener('click', () => {
  const c = correoCliente(), a = $('a-gmail'), m = $('a-mailto');
  if (!c) { $('out').textContent = 'No hay ítems aprobados.'; a.hidden = m.hidden = true; return; }
  $('out').textContent = `Para: ${c.para || '(escribe el correo del cliente)'}\nAsunto: ${c.asunto}\n\n${c.cuerpo}`;
  const q = `to=${encodeURIComponent(c.para)}&su=${encodeURIComponent(c.asunto)}&body=${encodeURIComponent(c.cuerpo)}`;
  const cuenta = Number.isInteger(P.gmail_cuenta) ? `u/${P.gmail_cuenta}/` : '';
  a.href = `https://mail.google.com/mail/${cuenta}?view=cm&fs=1&${q}`;
  m.href = `mailto:${encodeURIComponent(c.para)}?subject=${encodeURIComponent(c.asunto)}&body=${encodeURIComponent(c.cuerpo)}`;
  a.hidden = m.hidden = false;
  $('msg').textContent = c.para ? 'Correo listo: ábrelo en Gmail, revísalo y envíalo.' : 'Falta el correo del cliente.';
});

// Envío directo desde la bandeja (solo cuando el panel se abre desde bandeja.py)
if (ENV) {
  const b = document.createElement('button');
  b.type = 'button'; b.className = 'btn'; b.id = 'b-enviar'; b.textContent = 'Aprobar y enviar';
  $('b-mail').before(b);
  const yaEnv = () => (ENV.envios || []).slice(-1)[0];
  const marcar = () => { const u = yaEnv(); if (u) { b.textContent = 'Reenviar'; $('msg').textContent = `Enviada el ${u.fecha} a ${u.para}.`; } };
  marcar();
  b.addEventListener('click', async () => {
    const c = correoCliente();
    if (!c) { $('msg').textContent = 'No hay ítems aprobados.'; return; }
    $('out').textContent = `Para: ${c.para || '(falta el correo del cliente)'}\nAsunto: ${c.asunto}\n\n${c.cuerpo}`;
    if (!c.para) { $('msg').textContent = 'Falta el correo del cliente.'; $('c-mail').focus(); return; }
    const u = yaEnv();
    if (!confirm(`${u ? 'Ya se envió el ' + u.fecha + '. ¿Reenviar' : '¿Enviar'} la cotización a ${c.para}?\n\nTotal: ${c.total}\nAsunto: ${c.asunto}\n\nRevisa el texto de abajo antes de confirmar.`)) {
      $('msg').textContent = 'Envío cancelado. Revisa el correo abajo.'; return; }
    b.disabled = true; $('msg').textContent = 'Enviando…';
    try {
      const r = await fetch('/enviar', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Token': ENV.token},
        body: JSON.stringify({id: P.id, para: c.para, asunto: c.asunto, cuerpo: c.cuerpo, total: c.total, reenviar: !!u})});
      const d = await r.json();
      if (!r.ok) throw new Error(d.error || 'Error al enviar');
      (ENV.envios = ENV.envios || []).push(d.envio); marcar();
      $('msg').textContent = `Enviada a ${d.envio.para}. Queda en tus enviados y en la bandeja.`;
    } catch (e) { $('msg').textContent = 'No se envió: ' + e.message; }
    b.disabled = false;
  });
}
