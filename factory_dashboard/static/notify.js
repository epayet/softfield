// Browser notifications while a dashboard page is open (f5-12, ADR 18 item 4).
// The dashboard asks once with its own bar (f12-01, ADR 26 item 2) and uses a
// service worker to show notifications on Android too (f12-01, ADR 26 item 3).
// base.html's #live-poll fetches /live/bar's #live-facts every 5 s (f6-16, F324): the open
// Needs-you items (id -> text) and whether all the work is done. A hidden page
// polls nothing, so this looks by itself every 30 s (F384). Once allowed,
// after each look this compares them with what it saw last and notifies once per
// new item, and once when all done turns true. What it saw is kept in one key
// in localStorage (notify:seen), done tracked per project so moving between
// projects neither notifies again nor misses.
"use strict";

(() => {
  const supported = "Notification" in window;
  // ms: an older look (the dashboard was closed) is a first look again. Well past the hidden
  // look's 30 s, and Chrome's one timer a minute for a tab long hidden (F384 D5).
  const FRESH = 5 * 60_000;
  const HIDDEN_LOOK = 30_000; // ms between a hidden page's looks at its poll's address

  window.notifyOn = () => supported && Notification.permission === "granted";

  // The service worker registration (f12-01, ADR 26 item 3).
  let registration = null;

  // A notification of the page's own, whose tap opens its link here
  function direct(title, body, tag, link) {
    try {
      const note = new Notification(title, { body, tag });
      note.onclick = () => { window.focus(); if (link) window.location = link; };
    } catch (error) {
      // Chrome on Android shows only a service worker's notifications, and there is none
      console.warn("notify:", error);
    }
  }

  function show(title, body, tag, link) {
    if (!registration) return direct(title, body, tag, link);
    registration.showNotification(title, { body, tag, data: { link } })
      .catch(() => direct(title, body, tag, link));
  }

  function compare(facts) {
    const key = "notify:seen";
    const notices = JSON.parse(facts.dataset.notices);
    const done = facts.dataset.allDone === "true";
    const before = JSON.parse(localStorage.getItem(key) || "null");
    const project = facts.dataset.project;
    // keep done as an object by project name
    let doneMap = before && typeof before.done === "object" && before.done !== null ? before.done : null;
    // a stored done that is still a plain true or false (from before this change)
    // counts as no project seen: no notification on that look
    let oldShape = !doneMap;
    let prevDone = doneMap ? doneMap[project] : undefined;
    doneMap = doneMap || {};
    doneMap[project] = done;
    localStorage.setItem(key, JSON.stringify({ ids: Object.keys(notices), done: doneMap, at: Date.now() }));
    if (!before || Date.now() - before.at > FRESH) return; // what is already there isn't news
    const qs = "?project=" + encodeURIComponent(project);
    const fresh = Object.keys(notices)
      .filter(id => !before.ids.includes(id))
      .map(id => Object.assign({ tag: id }, notices[id]));
    // all done in the same look as a sign-off (the last review's verdict) joins it, never hides it
    if (done && !oldShape && prevDone === false) {
      fresh.push({ tag: "all-done", title: "All work done", body: "The queue is empty and nothing runs.", link: "/" + qs });
    }
    if (fresh.length === 1) {
      show(fresh[0].title, fresh[0].body, fresh[0].tag, fresh[0].link);
    } else if (fresh.length > 1) {
      const titles = fresh.map(notice => notice.title).join("\n");
      show(fresh.length + " things need you", titles, "bundle", "/planning" + qs);
    }
  }

  // A hidden page stops its live parts, so notifications take their own slow look (F384 D4):
  // its poll's address for the page's project, compared and swapped in nowhere.
  async function lookWhileHidden() {
    if (!document.hidden || !window.notifyOn()) return;
    const poller = document.querySelector("#live-poll, #live-needs-you");
    if (!poller) return;
    try {
      const answer = await fetch(poller.getAttribute("hx-get"));
      if (!answer.ok) return;
      const page = new DOMParser().parseFromString(await answer.text(), "text/html");
      const facts = page.querySelector("#live-facts");
      if (facts) compare(facts);
    } catch (_) {
      // the dashboard is away: the next look tries again
    }
  }
  setInterval(lookWhileHidden, HIDDEN_LOOK);

  // Listen for postMessage from the service worker (D3).
  function setupSwListener() {
    if (!navigator.serviceWorker) return;
    navigator.serviceWorker.addEventListener("message", (event) => {
      const msg = event.data;
      if (!msg || typeof msg.link !== "string") return;
      // Only a path on this dashboard: "//host" and "/\host" both leave it
      if (msg.link[0] !== "/" || msg.link[1] === "/" || msg.link[1] === "\\") return;
      window.location = msg.link;
    });
  }

  // The notification permission bar (f12-01, ADR 26 item 2).
  function setupBar() {
    if (!supported) return;
    const bar = document.getElementById("notify-bar");
    if (!bar) return;

    if (window.isSecureContext) {
      if (Notification.permission !== "default") return;
      if (localStorage.getItem("notify:asked")) return;
      bar.querySelector("[role=body]").textContent =
        "Get a notification when something needs you, or when all the work is done?";
      bar.querySelector('[data-action="yes"]').addEventListener("click", async () => {
        bar.hidden = true;
        // Chrome's prompt closed without an answer leaves "default": ask again on the next page
        if ((await Notification.requestPermission()) !== "default") {
          localStorage.setItem("notify:asked", "1");
        }
      });
      bar.querySelector('[data-action="no"]').addEventListener("click", () => {
        localStorage.setItem("notify:asked", "1");
        bar.hidden = true;
      });
    } else {
      // Chrome answers "denied" on an address it doesn't trust, so the steps don't wait for
      // "default". "Got it" has its own key: the question still comes once the address is
      // trusted (f12 review, F1 and F2).
      if (localStorage.getItem("notify:steps")) return;
      const origin = location.origin;
      bar.querySelector("[role=body]").innerHTML =
        "This address can&#39;t show notifications yet. In Chrome: " +
        "1. open <code>chrome://flags/#unsafely-treat-insecure-origin-as-secure</code> " +
        '<button type="button" class="copy-link" data-copy="' +
        encodeURIComponent("chrome://flags/#unsafely-treat-insecure-origin-as-secure") +
        '">Copy</button> ' +
        "in a new tab; " +
        "2. paste this address in its box: <code class=\"origin-code\">" +
        origin +
        "</code> " +
        '<button type="button" class="copy-link" data-copy="' +
        encodeURIComponent(origin) +
        '">Copy</button>; ' +
        "3. set it to Enabled and tap Relaunch. Then come back here.";
      for (const btn of bar.querySelectorAll(".copy-link")) {
        btn.addEventListener("click", async () => {
          const text = decodeURIComponent(btn.dataset.copy);
          try {
            await navigator.clipboard.writeText(text);
          } catch (_) {
            const ta = document.createElement("textarea");
            ta.value = text;
            document.body.appendChild(ta);
            ta.select();
            document.execCommand("copy");
            document.body.removeChild(ta);
          }
          btn.textContent = "Copied";
        });
      }
      bar.querySelector('[data-action="got-it"]').addEventListener("click", () => {
        localStorage.setItem("notify:steps", "1");
        bar.hidden = true;
      });
      bar.querySelector('[data-action="yes"]').hidden = true;
      bar.querySelector('[data-action="no"]').hidden = true;
      bar.querySelector('[data-action="got-it"]').removeAttribute("hidden");
    }
    bar.hidden = false;
  }

  // Register the service worker (f12-01, ADR 26 item 3).
  async function registerSw() {
    if (!navigator.serviceWorker) return;
    try {
      registration = await navigator.serviceWorker.register("/static/sw.js");
    } catch (_) {
      // Ignore: the SW may not be available.
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    setupBar();
    registerSw();
    setupSwListener();
    // The page's own facts are the first look, so the next poll's news shows at once
    const facts = document.querySelector("#live-facts");
    if (facts && window.notifyOn()) compare(facts);
    document.body.addEventListener("htmx:afterSwap", (event) => {
      const el = event.target.querySelector("#live-facts");
      if (el && window.notifyOn()) compare(el);
    });
  });
})();
