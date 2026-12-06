(() => {
  const selector = 'input[type="password"][name="password1"], input[type="password"][name="new_password"]';
  const rules = [
    {
      name: 'length',
      label: 'Al menos 8 caracteres',
      isValid: (value) => Array.from(value).length >= 8,
    },
    {
      name: 'uppercase',
      label: 'Una letra mayúscula',
      isValid: (value) => /\p{Lu}/u.test(value),
    },
    {
      name: 'special',
      label: 'Un carácter especial',
      isValid: (value) => Array.from(value).some(
        (character) => !/[\p{L}\p{N}\s]/u.test(character),
      ),
    },
  ];
  let nextId = 0;

  function initialize(input) {
    if (input.dataset.passwordRequirementsInitialized) {
      return;
    }

    input.dataset.passwordRequirementsInitialized = 'true';
    const checklist = document.createElement('section');
    checklist.className = 'password-checklist';
    checklist.id = `password-requirements-${++nextId}`;
    checklist.setAttribute('aria-label', 'Requisitos de seguridad de la contraseña');

    const heading = document.createElement('div');
    heading.className = 'password-checklist__heading';

    const title = document.createElement('strong');
    title.className = 'password-checklist__title';
    title.textContent = 'Seguridad de la contraseña';

    const count = document.createElement('span');
    count.className = 'password-checklist__count';
    count.textContent = `0/${rules.length}`;
    heading.append(title, count);

    const progress = document.createElement('div');
    progress.className = 'password-checklist__progress';
    progress.setAttribute('role', 'progressbar');
    progress.setAttribute('aria-label', 'Requisitos completados');
    progress.setAttribute('aria-valuemin', '0');
    progress.setAttribute('aria-valuemax', String(rules.length));
    progress.setAttribute('aria-valuenow', '0');

    const progressBar = document.createElement('span');
    progressBar.className = 'password-checklist__progress-bar';
    progress.append(progressBar);

    const list = document.createElement('ul');
    list.className = 'password-checklist__list';

    for (const rule of rules) {
      const item = document.createElement('li');
      item.className = 'password-checklist__item';
      item.dataset.rule = rule.name;

      const icon = document.createElement('span');
      icon.className = 'password-checklist__icon';
      icon.setAttribute('aria-hidden', 'true');
      icon.textContent = '○';

      const label = document.createElement('span');
      label.className = 'password-checklist__label';
      label.textContent = rule.label;
      item.append(icon, label);
      list.append(item);
    }

    checklist.append(heading, progress, list);
    input.insertAdjacentElement('afterend', checklist);
    const describedBy = (input.getAttribute('aria-describedby') || '')
      .split(/\s+/)
      .filter(Boolean);
    input.setAttribute(
      'aria-describedby',
      [...describedBy, checklist.id].join(' '),
    );

    function updateRequirements() {
      let completed = 0;
      for (const rule of rules) {
        const item = list.querySelector(`[data-rule="${rule.name}"]`);
        const valid = rule.isValid(input.value);
        if (valid) {
          completed += 1;
        }
        item.classList.toggle('is-complete', valid);
        item.querySelector('.password-checklist__icon').textContent =
          valid ? '✓' : '○';
      }
      count.textContent = `${completed}/${rules.length}`;
      progress.setAttribute('aria-valuenow', String(completed));
      progressBar.style.width = `${(completed / rules.length) * 100}%`;
      checklist.classList.toggle('is-complete', completed === rules.length);
    }

    input.addEventListener('input', updateRequirements);
    updateRequirements();
  }

  function initializeWithin(root) {
    if (root instanceof HTMLInputElement && root.matches(selector)) {
      initialize(root);
    }
    if (root.querySelectorAll) {
      root.querySelectorAll(selector).forEach(initialize);
    }
  }

  initializeWithin(document);
  new MutationObserver((mutations) => {
    for (const mutation of mutations) {
      for (const node of mutation.addedNodes) {
        initializeWithin(node);
      }
    }
  }).observe(document.body, { childList: true, subtree: true });
})();
