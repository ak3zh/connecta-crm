// Discount simulator on the order (deal) card – templates/order.html.
// Only a preview: nothing is saved and nothing is sent to the server.
//   final price  = price × (1 − discount / 100)
//   profit       = final price − cost
//   max discount = (1 − (cost + minimum profit) / price) × 100, rounded DOWN to the slider step (0.1),
//                  so the shown maximum can be chosen without going under the minimum profit.
// Money is counted in tiyn (1 ₸ = 100 tiyn) and the discount in tenths of a percent, so the checks
// use whole numbers and 15% is exactly 15%, not 14.999…%.
(function (root) {
  "use strict";

  const STEPS = 1000;                       // 100% / 0.1 = 1000 slider steps

  // "200 000", "200,000.50", "10,5" -> a number; "" -> null; letters -> NaN
  function parseNumber(text) {
    let s = String(text == null ? "" : text).replace(/[\s  ₸%]/g, "");
    if (s === "") return null;
    if (s.includes(",") && s.includes(".")) s = s.replace(/,/g, "");          // 200,000.50
    else if (/^-?\d{1,3}(,\d{3})+$/.test(s)) s = s.replace(/,/g, "");        // 200,000
    else s = s.replace(",", ".");                                             // 10,5
    return /^-?\d+(\.\d+)?$/.test(s) ? Number(s) : NaN;
  }

  const tiyn = (tenge) => Math.round(tenge * 100);

  // floor(a / b) for whole numbers, without float rounding up to the next number
  function floorDiv(a, b) {
    let q = Math.floor(a / b);
    while (q * b > a) q -= 1;
    while ((q + 1) * b <= a) q += 1;
    return q;
  }

  // The biggest discount (in tenths of a percent) that keeps the profit >= the minimum; null = not even 0%
  function maxDiscountTenths(price, cost, minProfit) {
    const room = price - cost - minProfit;                // tiyn
    if (room < 0) return null;
    return Math.min(STEPS, floorDiv(room * STEPS, price));
  }

  // price, cost, minProfit in tiyn (whole numbers), discount in tenths of a percent (0…1000)
  function simulate(price, cost, minProfit, tenths) {
    const final1000 = price * (STEPS - tenths);         // final price × 1000, exact
    const profit1000 = final1000 - cost * STEPS;
    const short1000 = minProfit * STEPS - profit1000;
    const max = maxDiscountTenths(price, cost, minProfit);
    return {
      final: final1000 / STEPS,                           // tiyn
      profit: profit1000 / STEPS,
      below: short1000 > 0,
      shortfall: short1000 > 0 ? short1000 / STEPS : 0,
      maxTenths: max,
      neverOk: max === null,
    };
  }

  const api = { parseNumber, tiyn, maxDiscountTenths, simulate, STEPS };
  if (typeof module === "object" && module.exports) module.exports = api;
  if (typeof document === "undefined") return;

  // ---------- the card ----------
  const MONEY = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });   // the same look as |money
  const money = (t) => (t < 0 ? "−" : "") + MONEY.format(Math.abs(Math.round(t)) / 100) + " ₸";

  document.querySelectorAll("[data-deal-sim]").forEach((box) => {
    const lang = document.documentElement.lang || "en";
    const comma = lang === "ru" || lang === "kk";
    const pct = (tenths) => {
      const s = (tenths / 10).toFixed(tenths % 10 ? 1 : 0);
      return comma ? s.replace(".", ",") : s;
    };
    const msg = (name, values) => (box.dataset[name] || "").replace(/\{(\w+)\}/g, (_, k) => values[k]);
    const $ = (name) => box.querySelector(`[data-sim="${name}"]`);
    const fields = { price: $("price"), cost: $("cost"), min: $("min"), pct: $("pct") };
    const range = $("range");
    const out = { final: $("final"), profit: $("profit"), max: $("max"), status: $("status"), result: $("result") };
    const useMax = $("use-max");
    const zone = $("zone");
    const KEY = "deal-sim:min-profit";

    try {                                                 // the last minimum profit typed in this browser
      const saved = localStorage.getItem(KEY);
      if (saved !== null && fields.min.value === "") fields.min.value = saved;
    } catch (e) { /* no storage */ }
    if (fields.min.value === "") fields.min.value = "0";

    function setError(name, text) {
      const input = fields[name];
      const note = box.querySelector(`[data-sim-error="${name}"]`);
      input.setAttribute("aria-invalid", text ? "true" : "false");
      note.textContent = text || "";
      note.hidden = !text;
    }

    function read() {
      const price = parseNumber(fields.price.value);
      const cost = parseNumber(fields.cost.value);
      const min = parseNumber(fields.min.value);
      const discount = parseNumber(fields.pct.value);
      const errors = {
        price: price === null || Number.isNaN(price) || price <= 0 ? msg("msgPrice", {}) : "",
        cost: cost === null || Number.isNaN(cost) || cost < 0 ? msg("msgCost", {}) : "",
        min: min === null || Number.isNaN(min) || min < 0 ? msg("msgMin", {}) : "",
        pct: discount === null || Number.isNaN(discount) || discount < 0 || discount > 100 ? msg("msgPct", {}) : "",
      };
      Object.keys(errors).forEach((k) => setError(k, errors[k]));
      const ok = !Object.values(errors).some(Boolean);
      return { ok, price, cost, min, tenths: ok ? Math.round(discount * 10) : 0 };
    }

    let maxTenths = null;
    function update() {
      const v = read();
      out.result.classList.remove("sim-bad", "sim-good");
      if (!v.ok) {
        out.final.textContent = out.profit.textContent = out.max.textContent = "–";
        out.status.textContent = msg("msgFix", {});
        useMax.disabled = true;
        zone.style.setProperty("--sim-max", "0%");
        return;
      }
      const r = simulate(tiyn(v.price), tiyn(v.cost), tiyn(v.min), v.tenths);
      maxTenths = r.maxTenths;
      out.final.textContent = money(r.final);
      out.profit.textContent = money(r.profit);
      out.max.textContent = r.neverOk ? "–" : pct(r.maxTenths) + "%";
      useMax.disabled = r.neverOk;
      zone.style.setProperty("--sim-max", r.neverOk ? "0%" : r.maxTenths / 10 + "%");
      if (r.neverOk) {
        out.status.textContent = "⚠ " + msg("msgNever", {}) + " " + msg("msgShort", { sum: money(r.shortfall) });
      } else if (r.below) {
        out.status.textContent = "⚠ " + msg("msgShort", { sum: money(r.shortfall) });
      } else {
        out.status.textContent = "✓ " + msg("msgOk", {});
      }
      out.result.classList.add(r.below ? "sim-bad" : "sim-good");
    }

    function setDiscount(tenths) {
      range.value = String(tenths / 10);
      fields.pct.value = pct(tenths);
      update();
    }

    range.addEventListener("input", () => setDiscount(Math.round(Number(range.value) * 10)));
    fields.pct.addEventListener("input", () => {
      const d = parseNumber(fields.pct.value);
      if (d !== null && !Number.isNaN(d) && d >= 0 && d <= 100) range.value = String(Math.round(d * 10) / 10);
      update();
    });
    fields.pct.addEventListener("change", () => {        // on leaving the field: snap to the 0.1 step
      const d = parseNumber(fields.pct.value);
      if (d !== null && !Number.isNaN(d) && d >= 0 && d <= 100) setDiscount(Math.round(d * 10));
    });
    ["price", "cost", "min"].forEach((name) => fields[name].addEventListener("input", update));
    fields.min.addEventListener("change", () => {
      const m = parseNumber(fields.min.value);
      try { if (m !== null && !Number.isNaN(m) && m >= 0) localStorage.setItem(KEY, fields.min.value.trim()); } catch (e) { /* private mode */ }
    });
    useMax.addEventListener("click", () => { if (maxTenths !== null) setDiscount(maxTenths); });
    box.addEventListener("submit", (e) => e.preventDefault());   // Enter in a field must not send anything

    box.hidden = false;
    setDiscount(Math.round((parseNumber(fields.pct.value) || 0) * 10));
  });
})(typeof window !== "undefined" ? window : globalThis);
