(() => {
  const filters = {
    letters: (value) => value.replace(/[^\p{L}\p{M}\s'’-]/gu, ''),
    digits: (value) => value.replace(/[^0-9]/g, ''),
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
})();
