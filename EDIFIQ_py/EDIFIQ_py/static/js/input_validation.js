(() => {
  const filters = {
    letters: (value) => value.replace(/[^\p{L}\p{M}\s'’-]/gu, ''),
    digits: (value) => value.replace(/[^0-9]/g, ''),
    alphanumeric: (value) => value.replace(/[^A-Za-z0-9]/g, ''),
  };
  const documentRules = {
    CC: {
      min: 6,
      max: 10,
      pattern: '[0-9]{6,10}',
      inputMode: 'numeric',
      filter: 'digits',
      title: 'La cédula de ciudadanía debe tener entre 6 y 10 dígitos.',
    },
    CE: {
      min: 6,
      max: 10,
      pattern: '[0-9]{6,10}',
      inputMode: 'numeric',
      filter: 'digits',
      title: 'La cédula de extranjería debe tener entre 6 y 10 dígitos.',
    },
    NIT: {
      min: 9,
      max: 10,
      pattern: '[0-9]{9,10}',
      inputMode: 'numeric',
      filter: 'digits',
      title: 'El NIT debe tener entre 9 y 10 dígitos.',
    },
    PA: {
      min: 6,
      max: 20,
      pattern: '[A-Za-z0-9]{6,20}',
      inputMode: 'text',
      filter: 'alphanumeric',
      title: 'El pasaporte debe tener entre 6 y 20 letras o números.',
    },
    TI: {
      min: 6,
      max: 10,
      pattern: '[0-9]{6,10}',
      inputMode: 'numeric',
      filter: 'digits',
      title: 'La tarjeta de identidad debe tener entre 6 y 10 dígitos.',
    },
  };
  const updateDocumentField = (select) => {
    const input = select.form?.querySelector(
      '[data-document-type-field="tipo_documento"]',
    );
    if (!(input instanceof HTMLInputElement) || input.disabled) {
      return;
    }

    const label = select.selectedOptions[0]?.textContent.trim() ?? '';
    const code = label.split(/[\s-]+/, 1)[0].toUpperCase();
    const rule = documentRules[code];
    if (!rule) {
      return;
    }
    input.minLength = rule.min;
    input.maxLength = rule.max;
    input.pattern = rule.pattern;
    input.inputMode = rule.inputMode;
    input.dataset.inputFilter = rule.filter;
    input.title = rule.title;
  };

  document.addEventListener('input', (event) => {
    const input = event.target;
    if (!(input instanceof HTMLInputElement) || input.disabled || input.readOnly) {
      return;
    }

    if (input.name === 'fecha_ingreso' && input.type === 'datetime-local') {
      const salida = input.form?.elements.namedItem('fecha_salida');
      if (salida instanceof HTMLInputElement && salida.type === 'datetime-local') {
        salida.min = input.value;
        if (salida.value && salida.value < input.value) {
          salida.value = '';
        }
      }
    }

    const filter = filters[input.dataset.inputFilter];
    if (!filter) {
      return;
    }

    const cursor = input.selectionStart ?? input.value.length;
    const filteredValue = filter(input.value).slice(0, input.maxLength);
    if (filteredValue === input.value) {
      return;
    }

    const filteredBeforeCursor = filter(input.value.slice(0, cursor))
      .slice(0, input.maxLength);
    input.value = filteredValue;
    input.setSelectionRange(
      filteredBeforeCursor.length,
      filteredBeforeCursor.length,
    );
  });

  document.addEventListener('change', (event) => {
    const select = event.target;
    if (select instanceof HTMLSelectElement && select.name === 'tipo_documento') {
      updateDocumentField(select);
    }
  });

  document.addEventListener('focusin', (event) => {
    const input = event.target;
    if (!(input instanceof HTMLInputElement) || !input.dataset.documentTypeField) {
      return;
    }
    const select = input.form?.querySelector(
      `select[name="${input.dataset.documentTypeField}"]`,
    );
    if (select instanceof HTMLSelectElement) {
      updateDocumentField(select);
    }
  });

  document.querySelectorAll('select[name="tipo_documento"]').forEach(updateDocumentField);
})();
