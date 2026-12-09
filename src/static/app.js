// Small helpers for every page (loaded at the end of base.html). Plain JavaScript, no libraries.

// 1. Light / dark theme: the button in the top menu. The choice is saved in this browser.
document.querySelector(".theme-toggle").addEventListener("click", () => {
  const dark = document.documentElement.dataset.theme !== "dark";
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  try { localStorage.setItem("theme", dark ? "dark" : "light"); } catch (e) {}
});

// 2. Phone menu: the ☰ button opens and closes the links
const menuButton = document.querySelector(".menu-toggle");
menuButton.addEventListener("click", () => {
  const open = document.getElementById("nav-links").classList.toggle("open");
  menuButton.setAttribute("aria-expanded", open);
});

// 3. "Team" drop-down: close it when you click somewhere else
document.addEventListener("click", (event) => {
  document.querySelectorAll(".nav-more[open]").forEach((menu) => {
    if (!menu.contains(event.target)) menu.removeAttribute("open");
  });
});

// 4. Messages (toasts): × closes them; green ones close by themselves after 8 seconds
//    (not while the mouse is on them). Red ones stay until you close them.
document.querySelectorAll(".toast").forEach((toast) => {
  const close = () => { toast.classList.add("hide"); setTimeout(() => toast.remove(), 200); };
  toast.querySelector(".toast-close").addEventListener("click", close);
  if (toast.classList.contains("msg-ok")) {
    let timer = setTimeout(close, 8000);
    toast.addEventListener("mouseenter", () => clearTimeout(timer));
    toast.addEventListener("mouseleave", () => { timer = setTimeout(close, 3000); });
  }
});

// 4b. "Collapse" buttons: hide or show a block (aria-controls = its id). The choice is saved in this browser.
document.querySelectorAll(".collapse-btn").forEach((button) => {
  const block = document.getElementById(button.getAttribute("aria-controls"));
  const key = "collapsed:" + button.dataset.save;
  const show = (open) => {
    block.hidden = !open;
    button.setAttribute("aria-expanded", open);
    button.querySelector(".collapse-label").textContent = open ? button.dataset.open : button.dataset.closed;
  };
  try { if (localStorage.getItem(key) === "1") show(false); } catch (e) {}
  button.addEventListener("click", () => {
    const open = block.hidden;
    show(open);
    try { open ? localStorage.removeItem(key) : localStorage.setItem(key, "1"); } catch (e) {}
  });
});

// 5. Tooltips: PK / FK / UNIQUE badges explain themselves; any element with data-tip="..." too
const TIPS = { pk: "Primary key: the unique ID of each row", fk: "Foreign key: points to the primary key of another table",
               uq: "UNIQUE: two rows cannot have the same value" };
document.querySelectorAll(".badge.pk, .badge.fk, .badge.uq").forEach((badge) => {
  const kind = ["pk", "fk", "uq"].find((k) => badge.classList.contains(k));
  if (!badge.dataset.tip) badge.dataset.tip = TIPS[kind];
});
const tip = document.createElement("div");
tip.className = "tooltip";
document.body.appendChild(tip);
document.addEventListener("mouseover", (event) => {
  const target = event.target.closest("[data-tip]");
  if (!target) { tip.classList.remove("show"); return; }
  tip.textContent = target.dataset.tip;
  const box = target.getBoundingClientRect();
  // "fixed" position, so a table with a scroll bar cannot cut the tooltip
  tip.style.left = Math.max(8, Math.min(box.left + box.width / 2 - tip.offsetWidth / 2, innerWidth - tip.offsetWidth - 8)) + "px";
  tip.style.top = (box.top - tip.offsetHeight - 8 < 0 ? box.bottom + 8 : box.top - tip.offsetHeight - 8) + "px";
  tip.classList.add("show");
});

// 6. Counters on the home page count up from 0 (skipped if the computer asks for less motion)
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
document.querySelectorAll("[data-count]").forEach((element) => {
  const target = Number(element.dataset.count);
  if (calm || !target) return;
  const start = performance.now();
  const step = (now) => {
    const progress = Math.min((now - start) / 900, 1);
    element.textContent = Math.round(target * (1 - Math.pow(1 - progress, 3)));   // fast, then slow
    if (progress < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
});

// 7. Search on the Orders page: hide rows that do not contain the text
const search = document.getElementById("table-search");
if (search) {
  search.addEventListener("input", () => {
    const text = search.value.trim().toLowerCase();
    let shown = 0;
    document.querySelectorAll("section.card table tr").forEach((row) => {
      if (row.querySelector("th")) return;                       // keep the header row
      const match = !text || row.textContent.toLowerCase().includes(text);
      row.hidden = !match;
      if (match) shown++;
    });
    const found = search.dataset.found || "{n} row(s) found";   // the text comes translated from the page
    document.getElementById("search-count").textContent = text ? found.replace("{n}", shown) : "";
  });
}

// 7b. A click anywhere on a row with data-href opens it (the number in the row is a normal link too)
document.querySelectorAll("tr[data-href]").forEach((row) => {
  row.addEventListener("click", (event) => {
    if (event.target.closest("a, button, input")) return;
    location.href = row.dataset.href;
  });
});

// 8. Cursor spotlight: a soft glow on the background follows the mouse (the look is in style.css).
//    Only with a real mouse / touchpad, and not when the person asked the system for less motion.
(() => {
  const mouse = window.matchMedia("(pointer: fine)");
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
  if (!mouse.matches || calm.matches) return;
  const root = document.documentElement;

  // The position goes to a constructed style sheet, not to a style="" attribute,
  // so it works even with a strict Content-Security-Policy. Old browsers: setProperty.
  let sheet = null;
  try {
    sheet = new CSSStyleSheet();
    document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
  } catch (error) {
    sheet = null;
  }

  let x = 0, y = 0, waiting = false;
  const paint = () => {                     // at most once per frame (requestAnimationFrame)
    waiting = false;
    if (sheet) sheet.replaceSync(`:root{--mx:${x}px;--my:${y}px}`);
    else { root.style.setProperty("--mx", `${x}px`); root.style.setProperty("--my", `${y}px`); }
  };
  const hide = () => root.classList.remove("spotlight-on");

  window.addEventListener("pointermove", (event) => {
    if (event.pointerType === "touch" || calm.matches) return;   // a finger has no cursor; "reduce motion" = off
    x = event.clientX;
    y = event.clientY;
    if (!waiting) {
      waiting = true;
      requestAnimationFrame(() => { paint(); root.classList.add("spotlight-on"); });
    }
  }, { passive: true });
  root.addEventListener("mouseleave", hide);        // the mouse left the page: fade out (0.4 s)
  window.addEventListener("blur", hide);
  calm.addEventListener("change", (event) => { if (event.matches) hide(); });
})();

// 9. The header stays in ONE row. If it wraps (long RU / KZ words, a narrow window), hide less important parts
//    step by step: search field -> menu icons -> the name -> tighter links -> links in the menu button (tight-1 ... 5).
(function fitHeader() {
  const nav = document.querySelector(".topnav");
  const brand = nav && nav.querySelector(".brand");
  const right = nav && nav.querySelector(".nav-right");
  if (!brand || !right) return;
  const steps = ["tight-1", "tight-2", "tight-3", "tight-4", "tight-4b", "tight-5"];
  const wrapped = () => right.getBoundingClientRect().top > brand.getBoundingClientRect().top + 12;
  const fit = () => {
    nav.classList.remove(...steps);
    if (window.innerWidth <= 1080) return;          // a tablet / phone has its own layout (style.css @media)
    for (const step of steps) {
      if (!wrapped()) break;
      nav.classList.add(step);
    }
  };
  fit();
  let frame = 0;
  window.addEventListener("resize", () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(fit); });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);
})();

// 10. Analytics charts (templates/dashboard.html): one readout for every bar, month, product and part.
//     The texts come from data-viz-* attributes and go in with textContent (never as HTML).
(function vizReadout() {
  const root = document.querySelector(".viz");
  const tip = root && root.querySelector(".viz-tip");
  if (!tip) return;
  document.body.appendChild(tip);                   // "fixed" must be relative to the window, not to an animated card
  const [value, label, extra] = [tip.querySelector("strong"), tip.querySelector("span"), tip.querySelector("small")];
  const marks = (target, on) => {
    const svg = target.closest("svg");
    if (!svg) return;
    svg.querySelectorAll(`[data-i="${target.dataset.i}"]:not(.viz-hit)`).forEach((m) => m.classList.toggle("on", on));
    const cross = svg.querySelector(".viz-cross");
    if (cross && target.dataset.cx) {
      cross.setAttribute("x1", target.dataset.cx);
      cross.setAttribute("x2", target.dataset.cx);
      cross.classList.toggle("on", on);
    }
  };
  const place = (x, y) => {
    const box = tip.getBoundingClientRect();
    tip.style.left = Math.min(x + 14, window.innerWidth - box.width - 8) + "px";
    tip.style.top = Math.max(8, y - box.height - 12) + "px";
  };
  const show = (target, x, y) => {
    value.textContent = target.dataset.vizValue;
    label.textContent = target.dataset.vizLabel;
    extra.textContent = target.dataset.vizExtra || "";
    tip.hidden = false;
    marks(target, true);
    place(x, y);
  };
  const hide = (target) => { tip.hidden = true; if (target) marks(target, false); };
  window.addEventListener("scroll", () => {          // the page moved under the pointer: the readout goes away
    tip.hidden = true;
    root.querySelectorAll(".on").forEach((m) => m.classList.remove("on"));
  }, { passive: true });
  root.querySelectorAll("[data-viz-value]").forEach((target) => {
    target.addEventListener("pointermove", (e) => show(target, e.clientX, e.clientY));
    target.addEventListener("pointerleave", () => hide(target));
    target.addEventListener("focus", () => { const r = target.getBoundingClientRect(); show(target, r.left + r.width / 2, r.top); });
    target.addEventListener("blur", () => hide(target));
  });
})();

// 11. Analytics: the chart type (line / columns / bars / pie) of every card, remembered in this browser.
(function vizSwitch() {
  document.querySelectorAll(".viz-switch").forEach((group) => {
    const key = group.dataset.chart;
    const views = document.querySelectorAll(`.viz-view[data-chart="${key}"]`);
    const show = (name) => {
      if (![...views].some((v) => v.dataset.view === name)) return;
      views.forEach((v) => { v.hidden = v.dataset.view !== name; });
      group.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === name)));
    };
    group.hidden = false;
    try { show(localStorage.getItem("viz-view:" + key)); } catch (e) { /* no storage: keep the first view */ }
    group.addEventListener("click", (e) => {
      const button = e.target.closest("button[data-view]");
      if (!button) return;
      show(button.dataset.view);
      try { localStorage.setItem("viz-view:" + key, button.dataset.view); } catch (err) { /* private mode */ }
    });
  });
})();

