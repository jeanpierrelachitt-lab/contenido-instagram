/**
 * Arma el formulario "Chacana Emprende 2026: cuéntanos cómo te fue".
 *
 * Cómo usarlo:
 * 1. Abre tu formulario en modo edición.
 * 2. Menú ⋮ (tres puntos, arriba a la derecha) > "Editor de secuencia de comandos" (Apps Script).
 * 3. Borra lo que aparezca, pega este archivo completo y guarda (Ctrl+S).
 * 4. Arriba elige la función "crearFormulario" y presiona "Ejecutar".
 * 5. Acepta los permisos (es tu propia cuenta). Vuelve al formulario y recarga.
 *
 * BORRAR_PREGUNTAS_EXISTENTES = true borra lo que ya tenga el formulario antes de crear las preguntas.
 */
const BORRAR_PREGUNTAS_EXISTENTES = true;

function crearFormulario() {
  const form = FormApp.getActiveForm();

  if (BORRAR_PREGUNTAS_EXISTENTES) {
    form.getItems().forEach(function (it) { form.deleteItem(it); });
  }

  form.setTitle('Chacana Emprende 2026: cuéntanos cómo te fue');
  form.setDescription(
    'Gracias por ser parte de Chacana Emprende. Queremos saber qué te dejaron los encuentros de 2026 ' +
    'y cómo construir juntos la próxima jornada. Son 5 minutos. Tus respuestas son confidenciales y solo ' +
    'se publicarán en forma agregada, salvo que autorices compartir tu testimonio.'
  );
  form.setConfirmationMessage(
    'Gracias. Con tus respuestas vamos a medir lo que logramos juntos y diseñar la próxima jornada de ' +
    'Chacana Emprende. Conectando Territorios, Fortaleciendo Comunidades.'
  );
  form.setProgressBar(true);
  form.setCollectEmail(false);

  // ---------- Sección 1 ----------
  form.addSectionHeaderItem().setTitle('Sobre ti');

  form.addCheckboxItem()
    .setTitle('¿En qué encuentros participaste?')
    .setChoiceValues([
      'Cumbre Chacana Emprende (junio)',
      'Encuentro Regional Chacana Emprende Atacama (23 de noviembre)'
    ])
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('¿Desde qué rol participaste?')
    .setChoiceValues([
      'Emprendedor o empresario indígena',
      'Emprendedor o empresario local',
      'Empresa minera o proveedora de la minería',
      'Sector público (gobierno, municipio, servicio público)',
      'Universidad o centro de investigación',
      'Organización social, comunidad o fundación'
    ])
    .showOtherOption(true)
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('¿Perteneces a algún pueblo originario?')
    .setChoiceValues([
      'Colla', 'Diaguita', 'Atacameño (lickanantay)', 'Aymara', 'Quechua', 'Mapuche',
      'No', 'Prefiero no decir'
    ])
    .showOtherOption(true)
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('Género')
    .setChoiceValues(['Mujer', 'Hombre', 'Otro', 'Prefiero no decir'])
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('¿Desde dónde participaste?')
    .setHelpText('Si es otra región u otro país, elige "Otro" y escríbelo.')
    .setChoiceValues([
      'Copiapó', 'Caldera', 'Chañaral', 'Diego de Almagro', 'Tierra Amarilla',
      'Vallenar', 'Huasco', 'Freirina', 'Alto del Carmen'
    ])
    .showOtherOption(true)
    .setRequired(true);

  // ---------- Sección 2 ----------
  form.addPageBreakItem().setTitle('Lo que pasó gracias a Chacana Emprende');

  form.addMultipleChoiceItem()
    .setTitle('¿Con cuántas personas o empresas nuevas hiciste contacto en los encuentros?')
    .setChoiceValues(['Ninguna', '1 a 2', '3 a 5', '6 a 10', 'Más de 10'])
    .setRequired(true);

  form.addCheckboxItem()
    .setTitle('Después del encuentro, ¿pasó alguna de estas cosas?')
    .setHelpText('Marca todas las que correspondan.')
    .setChoiceValues([
      'Tuve una reunión de seguimiento con alguien que conocí',
      'Envié o recibí una cotización',
      'Cerré una venta o un contrato',
      'Me sumé o empecé a ser proveedor de la minería',
      'Formé una alianza o un proyecto conjunto con otro emprendedor',
      'Postulé a un fondo o programa del que me enteré ahí',
      'Conseguí apoyo de una institución pública',
      'Todavía nada, pero tengo conversaciones en curso',
      'Nada de lo anterior'
    ])
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('Si cerraste negocios o contratos, ¿cuál es el monto aproximado?')
    .setHelpText('Opcional.')
    .setChoiceValues([
      'Menos de $1 millón', '$1 a $5 millones', '$5 a $20 millones',
      'Más de $20 millones', 'Prefiero no decir'
    ]);

  form.addMultipleChoiceItem()
    .setTitle('¿Esos contactos o resultados los habrías conseguido sin Chacana Emprende?')
    .setChoiceValues([
      'No, imposible sin el encuentro',
      'Tal vez, pero mucho más lento o difícil',
      'Sí, igual los habría conseguido'
    ])
    .setRequired(true);

  form.addParagraphTextItem()
    .setTitle('Cuéntanos un ejemplo concreto de algo que lograste o aprendiste gracias a Chacana Emprende.');

  // ---------- Sección 3 ----------
  form.addPageBreakItem().setTitle('Tu voz en Chacana Emprende');

  form.addScaleItem()
    .setTitle('¿Sentiste que tu experiencia y tu identidad fueron valoradas en los encuentros?')
    .setBounds(1, 5)
    .setLabels('Nada', 'Totalmente')
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('¿Te gustaría participar en definir el programa de la próxima jornada?')
    .setChoiceValues([
      'Sí, quiero ser parte del comité o de las mesas de trabajo',
      'Sí, respondiendo consultas como esta',
      'No por ahora'
    ])
    .setRequired(true);

  form.addParagraphTextItem()
    .setTitle('¿Qué temas o actores no pueden faltar en la próxima jornada?');

  // ---------- Sección 4 ----------
  form.addPageBreakItem().setTitle('Lo que significa Chacana');

  form.addTextItem()
    .setTitle('En una frase, ¿qué significa Chacana Emprende para ti?');

  form.addScaleItem()
    .setTitle('¿Qué tan probable es que recomiendes Chacana Emprende a otro emprendedor?')
    .setBounds(0, 10)
    .setLabels('Nada probable', 'Muy probable')
    .setRequired(true);

  // ---------- Sección 5 ----------
  form.addPageBreakItem()
    .setTitle('Testimonio y contacto (opcional)');

  form.addMultipleChoiceItem()
    .setTitle('¿Autorizas a Fundación Atacamita a usar tu ejemplo o tu frase como testimonio en postulaciones, informes y redes sociales?')
    .setChoiceValues([
      'Sí, con mi nombre y emprendimiento',
      'Sí, pero de forma anónima',
      'No'
    ]);

  form.addTextItem().setTitle('Nombre y emprendimiento u organización');

  form.addTextItem().setTitle('Email o WhatsApp, por si queremos contactarte para la próxima jornada');

  Logger.log('Formulario listo: ' + form.getEditUrl());
}
