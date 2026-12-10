// Idea plate handlers (F302: Edit first, Plant buttons' config-request; F327: Put them back;
// F321: on its way at the press; F302 D3: empty box greys Plant buttons).
// Each function is called from the template with a single attribute, e.g. onclick="ideaEdit(this)".

function ideaWordsChanged(box) {
  // F302 D3: an empty box greys out the Plant buttons.
  for (const b of box.closest('.idea').querySelectorAll('[data-press]')) {
    b.disabled = !box.value.trim();
  }
}

function ideaPutBack(button) {
  // F327: Put them back resets the box to its default (the lead's words).
  const box = button.closest('.idea').querySelector('textarea');
  box.value = box.defaultValue;
  box.dispatchEvent(new Event('input'));
}

function ideaSendWords(button, event) {
  // F302 D3: if the box is open, its value replaces the text in the plant's value JSON.
  const box = button.closest('.idea').querySelector('textarea');
  if (!box.hidden) {
    const p = event.detail.parameters;
    let v = typeof p.value === 'string' ? JSON.parse(p.value) : p.value;
    v.text = box.value;
    p.value = typeof v === 'string' ? v : JSON.stringify(v);
  }
}

function ideaOnItsWay(button) {
  // F321: the plate turns "on its way" at the press, before the answer comes.
  const plate = button.closest('.idea');
  plate.classList.add('on-its-way');
  plate.querySelector('.way').hidden = false;
  const textarea = plate.querySelector('textarea');
  if (textarea) textarea.readOnly = true;
  const leadWords = plate.querySelector('.lead-words');
  if (leadWords) leadWords.remove();
  plate.querySelector('.actions').remove();
}

function ideaEdit(button) {
  // F302 D4: Edit first opens a box holding the text the plant sends.
  const plate = button.closest('.idea');
  const box = plate.querySelector('textarea');
  const outer = JSON.parse(plate.querySelector('[data-press]').getAttribute('hx-vals'));
  const inner = typeof outer.value === 'string' ? JSON.parse(outer.value) : outer.value;
  box.defaultValue = inner.text;
  box.value = button.dataset.sent || box.defaultValue;
  for (const el of plate.querySelectorAll('[data-editing]')) {
    el.hidden = false;
  }
  plate.querySelector('[data-view]').hidden = true;
  button.hidden = true;
  box.focus();
}
