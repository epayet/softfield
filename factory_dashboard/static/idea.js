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
  // F380: when the lane switch is on and the value has ask: true, add lane: true.
  const plate = button.closest('.idea');
  const box = plate.querySelector('textarea');
  if (!box.hidden) {
    const p = event.detail.parameters;
    const v = JSON.parse(p.value);
    v.text = box.value;
    p.value = JSON.stringify(v);
  }
  const lane = plate.querySelector('[data-lane]');
  if (lane && lane.getAttribute("aria-pressed") === "true") {
    const p = event.detail.parameters;
    const v = JSON.parse(p.value);
    if (v.ask) {
      v.lane = true;
      p.value = JSON.stringify(v);
    }
  }
}

function ideaOnItsWay(button) {
  // F321: the plate turns "on its way" at the press, before the answer comes.
  // F380: remove the lane switch too.
  const plate = button.closest('.idea');
  plate.classList.add('on-its-way');
  const way = plate.querySelector('.way');
  const lane = plate.querySelector('[data-lane]');
  if (lane && lane.getAttribute("aria-pressed") === "true") {
    way.textContent = "On its way · fast lane · planted at the runner's next pick";
  } else {
    way.textContent = "On its way · planted at the runner's next pick";
  }
  way.hidden = false;
  const textarea = plate.querySelector('textarea');
  if (textarea) textarea.readOnly = true;
  const leadWords = plate.querySelector('.lead-words');
  if (leadWords) leadWords.remove();
  plate.querySelector('.actions').remove();
  if (lane) lane.remove();
}

function ideaEdit(button) {
  // F302 D4: Edit first opens a box holding the text the plant sends.
  const plate = button.closest('.idea');
  const box = plate.querySelector('textarea');
  box.defaultValue = JSON.parse(plate.querySelector('[data-press]').getAttribute('hx-vals')).value.text;
  box.value = button.dataset.sent || box.defaultValue;
  for (const el of plate.querySelectorAll('[data-editing]')) {
    el.hidden = false;
  }
  plate.querySelector('[data-view]').hidden = true;
  button.hidden = true;
  box.focus();
}

// Memory plate handlers (F180-19 D15): Edit opens the line's words in a box, and the verb
// button, relabelled "Remember this" / "Change to this", sends them through ideaSendWords.

function memoryWordsChanged(box) {
  // An empty box, or only spaces, greys out the verb button: it can't be sent.
  box.closest('.idea').querySelector('.actions .go').disabled = !box.value.trim();
}

function memoryEditing(plate, on) {
  // One switch between the plate as drawn and its open box.
  for (const el of plate.querySelectorAll('[data-editing]')) el.hidden = !on;
  for (const el of plate.querySelectorAll('[data-view], q, .from')) el.hidden = on;
  const keep = plate.querySelector('.actions .go');
  if (on) {
    keep.dataset.label = keep.textContent;
    keep.textContent = keep.dataset.editingLabel;
  } else {
    keep.textContent = keep.dataset.label;
    keep.disabled = false;
  }
}

function memoryEdit(button) {
  // The box starts from the words the verb button would send (a Change's new line).
  const plate = button.closest('.idea');
  const box = plate.querySelector('textarea');
  const keep = plate.querySelector('.actions .go');
  box.value = JSON.parse(JSON.parse(keep.getAttribute('hx-vals')).value).text;
  memoryEditing(plate, true);
  memoryWordsChanged(box);
  box.focus();
}

function memoryCancel(button) {
  // Cancel closes the box and leaves the plate as it was.
  const plate = button.closest('.idea');
  memoryEditing(plate, false);
  plate.querySelector('textarea').value = '';
}

// Ask the lead (F180-20 D16): opens a box for the owner's question, sends it as a
// plan_message to the suggestion's thread, quoting the line first.

function memoryAsk(button) {
  // Opens the Ask the lead box on the plate.
  const plate = button.closest('.idea');
  const box = plate.querySelector('textarea[data-ask-box]');
  // Build the quoted line from the plate's data attributes.
  const verb = plate.dataset.verb || '';
  const scope = plate.dataset.scope || '';
  const q = plate.querySelector('q');
  const text = q ? q.textContent : '';
  const line = verb && scope ? `> ${verb.charAt(0).toUpperCase() + verb.slice(1)} (${scope}): ${text}` : (text ? `> ${text}` : '');
  box.value = line ? line + '\n\n' : '';
  box.hidden = false;
  box.focus();
  button.hidden = true;
  // Show the hint and the send button.
  const hint = plate.querySelector('[data-ask-hint]');
  if (hint) hint.hidden = false;
  const askSend = plate.querySelector('[data-ask-send]');
  if (askSend) askSend.hidden = false;
  const askCancel = plate.querySelector('[data-ask-cancel]');
  if (askCancel) askCancel.hidden = false;
}

function memoryAskChanged(box) {
  // An empty box, or only spaces, greys out the send button.
  const askSend = box.closest('.idea').querySelector('[data-ask-send]');
  if (askSend) {
    askSend.disabled = !box.value.trim();
  }
}

function memoryAskSend(button) {
  // Sends the owner's words as a plan_message to the thread, quoting the line.
  const plate = button.closest('.idea');
  const box = plate.querySelector('textarea[data-ask-box]');
  const trimmed = box.value.trim();
  if (!trimmed) return;
  // Build the plan_message value.
  const verb = plate.dataset.verb || '';
  const scope = plate.dataset.scope || '';
  const q = plate.querySelector('q');
  const text = q ? q.textContent : '';
  const line = verb && scope ? `> ${verb.charAt(0).toUpperCase() + verb.slice(1)} (${scope}): ${text}` : (text ? `> ${text}` : '');
  const quoted = line ? line + '\n\n' : '';
  const ownerWords = trimmed.startsWith(quoted) ? trimmed.slice(quoted.length) : trimmed;
  const fullText = quoted ? quoted + ownerWords : trimmed;
  const suggestionId = plate.dataset.id || '';
  const thread = plate.dataset.thread || '';
  const project = plate.dataset.project || '';
  // Send as an htmx request.
  htmx.ajax('POST', '/requests', {
    target: plate.querySelector('[id^="memory-status-"]') || plate,
    swap: 'innerHTML',
    values: {
      kind: 'plan_message',
      subject: thread,
      project: project,
      value: JSON.stringify({ text: fullText, comments: {}, about: suggestionId }),
    },
  });
  // Close the box.
  box.hidden = true;
  box.value = '';
  plate.querySelector('[data-view][onclick="memoryAsk(this)"]').hidden = false;
  const hint = plate.querySelector('[data-ask-hint]');
  if (hint) hint.hidden = true;
  plate.querySelector('[data-ask-send]').hidden = true;
  plate.querySelector('[data-ask-cancel]').hidden = true;
}

function memoryAskCancel(button) {
  // Cancel closes the Ask the lead box.
  const plate = button.closest('.idea');
  const box = plate.querySelector('textarea[data-ask-box]');
  box.hidden = true;
  box.value = '';
  plate.querySelector('[data-view][onclick="memoryAsk(this)"]').hidden = false;
  const hint = plate.querySelector('[data-ask-hint]');
  if (hint) hint.hidden = true;
  plate.querySelector('[data-ask-send]').hidden = true;
  plate.querySelector('[data-ask-cancel]').hidden = true;
}

// F380: the Fast lane switch on the idea plate.
function ideaLane(button) {
  const plate = button.closest('.idea');
  const lane = plate.querySelector('[data-lane]');
  const on = lane.getAttribute("aria-pressed") !== "true";
  lane.setAttribute("aria-pressed", String(on));
  plate.classList.toggle("lane-on", on);
  plate.querySelectorAll('[data-way]').forEach(function (b) {
    const way = b.dataset.way;
    if (way === "ask") {
      b.className = on ? "btn first" : "btn go";
      b.textContent = on ? "Ask · fast lane" : "Plant and ask the lead";
      if (on && !b.querySelector("i")) {
        const i = document.createElement("i");
        b.insertBefore(i, b.firstChild);
      } else if (!on) {
        const i = b.querySelector("i");
        if (i) i.remove();
      }
    } else if (way === "build") {
      b.className = on ? "btn first" : "btn build";
      b.textContent = on ? "Build · fast lane" : "Plant and build";
      if (on && !b.querySelector("i")) {
        const i = document.createElement("i");
        b.insertBefore(i, b.firstChild);
      } else if (!on) {
        const i = b.querySelector("i");
        if (i) i.remove();
      }
    } else {
      b.disabled = on;
    }
  });
}
