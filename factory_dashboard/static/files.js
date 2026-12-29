// Files sent with a plant or a message (F268 D4, ADR 49 item 1): the Plant box and a thread's
// reply box. Picked, pasted or dropped, they show in the form's [data-tray] until the send, and
// go as they are: nothing here changes a byte. Every listener is on the document, as both forms
// are drawn again after a send; a new form starts with no files.
//
// For the page: files(form) is the value's `files`, undefined with none, so a send without files
// is what it always was; emptyFiles(form) goes where the page empties the box's text.

(() => {
  // POST /requests refuses the same (MAX_FILES and MAX_FILE_BYTES in requests.py)
  const MOST = 6;
  const MB = 1024 * 1024;
  const BIGGEST = 25 * MB;
  const PICTURES = ["image/png", "image/jpeg", "image/gif", "image/webp"];
  const held = new WeakMap();  // a form's files: {name, size, tile, read, data once read, failed}
  const waiting = new WeakSet();  // forms sent while a file was still being read

  const listOf = (form) => held.get(form) || [];
  const trayOf = (form) => form.querySelector("[data-tray]");
  const boxOf = (target) => {
    const form = target instanceof Element ? target.closest("form") : null;
    return form && trayOf(form) ? form : null;
  };
  const sending = (form) => form.querySelector(".sending") !== null;

  function element(tag, look, words = "") {
    const el = document.createElement(tag);
    el.className = look;
    el.textContent = words;
    return el;
  }

  function sizeOf(bytes) {
    if (bytes < 1024) return `${bytes} bytes`;
    if (bytes < MB) return `${Math.round(bytes / 1024)} KB`;
    return `${(bytes / MB).toFixed(1)} MB`;
  }

  function tileOf(file) {
    const picture = PICTURES.includes(file.type);
    const tile = element("div", picture ? "thumb" : "chip");
    tile.dataset.file = "";
    tile.title = file.name;
    if (picture) {
      const img = document.createElement("img");
      img.alt = file.name;
      img.onload = () => URL.revokeObjectURL(img.src);
      img.src = URL.createObjectURL(file);
      tile.append(img, element("span", "size", sizeOf(file.size)));
    } else {
      const ending = /\.([^.]{1,5})$/.exec(file.name);
      tile.append(
        element("b", "", ending ? ending[1].toUpperCase() : "FILE"),
        element("span", "fname", file.name),
        element("span", "fsize", sizeOf(file.size)),
      );
    }
    const remove = element("button", "x", "✕");
    remove.type = "button";
    remove.setAttribute("aria-label", `Remove ${file.name}`);
    tile.append(remove);
    return tile;
  }

  // The tray as it is now, with a line for each thing just refused; empty, its style sheet
  // draws the drop hint
  function draw(form, refused = []) {
    const list = listOf(form);
    const count = `${list.length} file${list.length === 1 ? "" : "s"} · up to ${MOST}, ${BIGGEST / MB} MB each`;
    trayOf(form).replaceChildren(
      ...(list.length ? [element("span", "tray-label", count)] : []),
      ...list.map((item) => item.tile),
      ...refused.map((words) => element("p", "tray-refused", words)),
    );
  }

  function read(form, item, file) {
    return new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = () => {
        item.data = reader.result;
        resolve();
      };
      reader.onerror = () => {  // a folder, or a file gone since it was picked
        item.failed = true;
        held.set(form, listOf(form).filter((other) => other !== item));
        draw(form, [`${item.name} couldn't be read, so it isn't added`]);
        resolve();
      };
      reader.readAsDataURL(file);
    });
  }

  function add(form, picked) {
    if (sending(form)) {
      draw(form, ["Your words are on their way: add a file to the next ones"]);
      return;
    }
    const list = [...listOf(form)];
    const refused = [];
    for (const file of picked) {
      if (file.size > BIGGEST) {
        refused.push(`${file.name} isn't added: it is over ${BIGGEST / MB} MB`);
      } else if (list.length >= MOST) {
        refused.push(`${file.name} isn't added: ${MOST} files at most`);
      } else {
        const item = { name: file.name, size: file.size, tile: tileOf(file) };
        item.read = read(form, item, file);
        list.push(item);
      }
    }
    held.set(form, list);
    draw(form, refused);
  }

  window.files = (form) => {
    const list = listOf(form);
    return list.length ? list.map(({ name, data }) => ({ name, data })) : undefined;
  };

  window.emptyFiles = (form) => {
    held.delete(form);
    draw(form);
  };

  document.addEventListener("click", (event) => {
    const form = boxOf(event.target);
    if (!form) return;
    if (event.target.closest("[data-add-file]")) form.querySelector("input[type=file]").click();
    const tile = event.target.closest(".x")?.closest("[data-file]");
    if (!tile || sending(form)) return;
    held.set(form, listOf(form).filter((item) => item.tile !== tile));
    draw(form);
  });

  document.addEventListener("change", (event) => {
    const form = boxOf(event.target);
    if (!form || event.target.type !== "file") return;
    add(form, [...event.target.files]);
    event.target.value = "";  // so the same file can be picked again after its ✕
  });

  // The paste itself goes on: words copied with a picture still land in the box
  document.addEventListener("paste", (event) => {
    const form = boxOf(event.target);
    const pasted = [...(event.clipboardData?.files || [])];
    if (form && pasted.length) add(form, pasted);
  });

  const dragsFiles = (event) => event.dataTransfer?.types.includes("Files");
  const hint = document.querySelector(".drop-hint");
  const HINT_DRAG = "Drop the file here";
  const HINT_DEFAULT = "Drop or paste a file here";
  document.addEventListener("dragover", (event) => {
    const form = boxOf(event.target);
    if (!form || !dragsFiles(event)) return;
    event.preventDefault();  // else the browser opens the file in the page's place
    form.classList.add("dropping");
    if (hint) { hint.textContent = HINT_DRAG; hint.classList.add("drop"); }
  });
  document.addEventListener("dragleave", (event) => {
    const form = boxOf(event.target);
    if (form && !form.contains(event.relatedTarget)) {
      form.classList.remove("dropping");
      if (hint) { hint.textContent = HINT_DEFAULT; hint.classList.remove("drop"); }
    }
  });
  document.addEventListener("drop", (event) => {
    const form = boxOf(event.target);
    if (!form || !dragsFiles(event)) return;
    event.preventDefault();
    form.classList.remove("dropping");
    add(form, [...event.dataTransfer.files]);
  });

  // Before htmx builds the value: files with no words are held back, as the runner refuses a
  // message without any, and a send pressed while a file is still being read waits for it.
  document.addEventListener("htmx:confirm", (event) => {
    const { elt: form, issueRequest } = event.detail;
    if (!listOf(form).length) return;
    const boxes = [form.elements.text, ...document.querySelectorAll("textarea.comment")];
    if (!boxes.some((box) => box.value.trim())) {
      event.preventDefault();
      draw(form, ["Write a few words too: what should the lead look at?"]);
      return;
    }
    const unread = () => listOf(form).filter((item) => !item.data);
    if (!unread().length) return;
    event.preventDefault();
    if (waiting.has(form)) return;
    waiting.add(form);
    (async () => {
      let failed = false;
      while (unread().length) {
        const reading = unread();
        await Promise.all(reading.map((item) => item.read));
        failed ||= reading.some((item) => item.failed);
      }
      waiting.delete(form);
      if (!failed) issueRequest(true);  // failed: the tray says which, and the owner decides
    })();
  });

  // base.html gives an answer 30 s, too short for 150 MB over Wi-Fi: 2 s more a MB
  document.addEventListener("htmx:before-request", (event) => {
    const { elt, xhr } = event.detail;
    const bytes = listOf(elt).reduce((sum, item) => sum + item.size, 0);
    if (bytes && !window.sendingTimeout) xhr.timeout = 30000 + 2000 * Math.ceil(bytes / MB);
  });

  // Files waiting in a box are lost by a redraw or a reload, as typed words are
  const nothingToLose = window.nothingToLose;
  window.nothingToLose = () => !document.querySelector("form [data-file]") && nothingToLose();
})();
