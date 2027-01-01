const { JSDOM, VirtualConsole } = require("jsdom");
const fs = require("fs");
const src = fs.readFileSync(require("path").join(__dirname, "../../custom_components/valve_watch/frontend/valve-watch-card.js"), "utf8");

let fails = 0;
const ck = (name, cond) => { console.log((cond ? "ok   " : "FAIL ") + name); if (!cond) fails++; };

// jsdom runs plain scripts only, so the module gets its own scope and its address here
const CARD_URL = "http://ha.local/valve_watch_static/valve-watch-card.js";
const load = (w, url = CARD_URL) => w.eval(`(() => {${src.replaceAll("import.meta.url", JSON.stringify(url))}\n})()`);
const fallback = src.match(/const FALLBACK_VERSION = "([^"]+)"/)[1];

function makeWindow() {
  const dom = new JSDOM("<!doctype html><body></body>", { runScripts: "outside-only", pretendToBeVisual: true });
  const w = dom.window;
  load(w);
  return w;
}

const NOW = Date.now();
const room = (o) => ({
  key: "k", name: "Raum", climate: "climate.x", valve_entity: "sensor.v_" + (o.key || "k"), hidden_entity: "binary_sensor.h_" + (o.key || "k"),
  available: true, mode: "heat", action: "idle", source: "idle", setpoint: 21, current: 19.5, pct: 15, open_deg: 30, close_deg: 85,
  heating: true, hidden: true, window_open: null, battery: null,
  heat_min: { day: 125, week: 400, month: 900 }, hidden_min: { day: 90, week: 200, month: 300 }, warnings: [], warning_since: {}, ...o,
});
const rooms = [
  room({ key: "buro", name: "Büro" }),
  room({ key: "flur", name: "Flur", action: "heating", source: "heating", pct: 40, hidden: false, current: 18.2 }),
  room({ key: "kueche", name: "Küche", pct: 0, heating: false, hidden: false, open_deg: 0, close_deg: 100, warnings: ["battery_low"], warning_since: { battery_low: new Date(NOW - 95 * 60000).toISOString() }, battery: 12 }),
];
const hass = (lang = "de", withRooms = rooms) => ({
  language: lang, themes: { darkMode: false },
  states: { "sensor.valve_watch_heating_rooms": { state: "2", attributes: { valve_watch: true, total_rooms: 3, hidden_rooms: 1, rooms: withRooms } } },
  callWS: async (msg) => {
    ck("history WS type", msg.type === "history/history_during_period");
    const t0 = NOW - 24 * 3600 * 1000;
    return {
      "sensor.v_buro": [{ s: "0", lu: t0 / 1000 }, { s: "15", lu: (NOW - 6 * 3600e3) / 1000 }],
      "binary_sensor.h_buro": [{ s: "off", lu: t0 / 1000 }, { s: "on", lu: (NOW - 6 * 3600e3) / 1000 }],
      "sensor.v_flur": [{ s: "0", lu: t0 / 1000 }, { s: "40", lu: (NOW - 3 * 3600e3) / 1000 }, { s: "0", lu: (NOW - 1 * 3600e3) / 1000 }],
      "binary_sensor.h_flur": [{ s: "off", lu: t0 / 1000 }],
    };
  },
});

(async () => {
  // ---- language from the settings of the integration
  {
    const w = makeWindow();
    const el = w.document.createElement("valve-watch-card");
    el.setConfig({ type: "custom:valve-watch-card" });
    w.document.body.appendChild(el);
    const show = (setting, own) => {
      const h = hass(own);
      h.states["sensor.valve_watch_heating_rooms"].attributes.language = setting;
      el.hass = h;
      return el._lang();
    };
    ck("language: auto follows Home Assistant", show("auto", "de") === "de" && show("auto", "en") === "en");
    const text = () => el.shadowRoot.textContent;
    show("de", "en");
    const german = text();
    ck("language: the setting wins", el._lang() === "de" && show("en", "de") === "en");
    ck("language: a change draws the card again", text() !== german);
  }

  // ---- pure functions
  const w0 = makeWindow();
  const Card = w0.customElements.get("valve-watch-card");
  const start = 0, end = 4000, n = 4;
  const b = Card.buckets(
    [{ t: 0, v: "0" }, { t: 1500, v: "50" }, { t: 3000, v: "unavailable" }],
    start, end, n
  );
  ck("bucket 0 avg 0", b[0].avg === 0);
  ck("bucket 1 half/half = 25", Math.abs(b[1].avg - 25) < 1e-9);
  ck("bucket 2 avg 50", b[2].avg === 50);
  ck("bucket 3 unavailable = no data", b[3].avg === null);
  ck("parse minimal history", Card.parseHistory({ a: [{ s: "1", lu: 10 }, { state: "2", last_updated: "2026-01-01T00:00:00Z" }] }).a.length === 2);
  ck("window customCards", w0.customCards.some((c) => c.type === "valve-watch-card"));

  // ---- DE render
  const w = makeWindow();
  const card = w.document.createElement("valve-watch-card");
  w.document.body.appendChild(card);
  card.setConfig({ type: "custom:valve-watch-card" });
  card.hass = hass("de");
  await new Promise((r) => setTimeout(r, 50));
  const q = (s) => card.shadowRoot.querySelector(s);
  const qa = (s) => [...card.shadowRoot.querySelectorAll(s)];
  const text = card.shadowRoot.textContent;
  ck("title", q("h2").textContent === "Valve Watch");
  ck("chip: 2 von 3 heizen", text.includes("2 von 3 heizen"));
  ck("heating while idle is no finding", !text.includes("unbemerkt") && !text.includes("trotz Leerlauf"));
  ck("chip: 1 Warnung", text.includes("1 Warnung"));
  ck("3 rooms", qa(".room").length === 3);
  ck("idle opening shows as heating", qa(".room")[0].querySelector(".status").textContent === "heizt" && qa(".pct")[0].textContent.startsWith("15 %"));
  ck("idle opening looks like heating", qa(".room")[0].classList.contains("heat"));
  ck("flur bar width 40%", qa(".room")[1].querySelector(".bar i").style.width === "40%");
  ck("temps formatted de", qa(".temps")[0].textContent.includes("19,5°Soll 21°"));
  ck("warn mark only kueche", qa(".warnmark").length === 1);
  ck("no history strip in the list", qa(".strip").length === 0);

  // expand
  qa(".head")[0].click();
  ck("expanded", qa(".room")[0].classList.contains("open") && qa(".head")[0].getAttribute("aria-expanded") === "true");
  const d = qa(".room")[0].querySelector(".detail").textContent;
  ck("detail: source 100 - closing", d.includes("100 − Schließwinkel (85 %)"));
  ck("detail: heating time", d.includes("heute 2 h 5 min") && d.includes("Woche 6 h 40 min"));
  ck("detail: hidden today 1 h 30", d.includes("1 h 30 min"));
  qa(".head")[2].click();
  const dk = qa(".room")[2].querySelector(".detail").textContent;
  ck("warning text + since", dk.includes("Batterie fast leer") && dk.includes("seit 1 h 35 min"));
  ck("battery row", dk.includes("12 %"));
  qa(".head")[1].click();
  ck("strips in the details", qa(".strip").length === 2 && qa(".strip b").length === 96);
  ck("buro has heat bars", qa(".room")[0].querySelectorAll(".strip b.heat").length > 0);
  ck("flur has heat bars", qa(".room")[1].querySelectorAll(".strip b.heat").length > 0 );
  ck("kueche no history -> no strip", qa(".room")[2].querySelector(".strip") === null);
  ck("tooltip data present", qa(".strip b")[0].dataset.tip.includes("–"));

  // sort by valve
  card.setConfig({ type: "x", sort: "valve" });
  card.hass = hass("de");
  ck("sorted by valve: Flur first", qa(".name")[0].textContent.startsWith("Flur"));

  // EN + dark + timeline off
  const card2 = w.document.createElement("valve-watch-card");
  w.document.body.appendChild(card2);
  card2.setConfig({ type: "x", show_timeline: false, title: "Radiators" });
  const h = hass("en"); h.themes.darkMode = true;
  card2.hass = h;
  const t2 = card2.shadowRoot.textContent;
  ck("EN strings", t2.includes("2 of 3 heating") && !t2.includes("1 hidden") && !t2.includes("Heating while idle") && t2.includes("Radiators"));
  ck("dark attr", card2.hasAttribute("dark"));
  ck("no strips when disabled", card2.shadowRoot.querySelectorAll(".strip").length === 0);

  // no entity
  const card3 = w.document.createElement("valve-watch-card");
  card3.setConfig({ type: "x" });
  card3.hass = { language: "de", themes: {}, states: {}, callWS: async () => ({}) };
  ck("no entity message", card3.shadowRoot.textContent.includes("Valve Watch nicht gefunden"));

  // XSS safety
  const card4 = w.document.createElement("valve-watch-card");
  card4.setConfig({ type: "x", show_timeline: false });
  card4.hass = hass("de", [room({ name: '<img src=x onerror=alert(1)>' })]);
  ck("names are escaped", card4.shadowRoot.querySelector("img") === null);

  // unchanged hass does not rerender
  const before = card.shadowRoot.querySelector("ha-card");
  card.hass = hass("de");
  ck("same data -> no re-render", card.shadowRoot.querySelector("ha-card") === before);

  // ---- designs
  const make = (config, setting) => {
    const el = w.document.createElement("valve-watch-card");
    w.document.body.appendChild(el);
    el.setConfig({ type: "x", show_timeline: false, ...config });
    const hs = hass("de");
    if (setting) hs.states["sensor.valve_watch_heating_rooms"].attributes.card_design = setting;
    el.hass = hs;
    return el.shadowRoot;
  };
  ck("classic is the default", !make({}).querySelector(".vc"));
  ck("auto follows the settings", !!make({}, "modern").querySelector(".vc"));
  ck("card can force classic", !make({ design: "classic" }, "modern").querySelector(".vc"));
  const m = make({ design: "modern" }, "classic");
  ck("card can force modern", m.querySelectorAll(".vc .room").length === 3);
  ck("tile colors", [...m.querySelectorAll(".vc .room")].map((e) => e.classList[1]).join() === "heat,heat,warn");
  ck("summary under the title", m.querySelector(".meta").textContent === "2 von 3 heizen · 1 Warnung");
  ck("modern sorted by name", [...make({ design: "modern", sort: "name" }).querySelectorAll(".name")].map((e) => e.textContent.trim()).join() === "Büro,Flur,Küche");
  m.querySelector(".head").click();
  ck("modern details open", m.querySelector(".room").classList.contains("open"));

  // ---- notice after an update
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const open = async ({ version, before, cardUrl, cards = 1, lang = "de", data = hass(lang) }) => {
    // jsdom cannot navigate, it reports every location.reload() as an error instead
    let reloads = 0;
    const virtualConsole = new VirtualConsole();
    virtualConsole.on("jsdomError", (e) => { if (/navigation/.test(e.message)) reloads++; else throw e; });
    const { window } = new JSDOM("<!doctype html><body></body>", { runScripts: "outside-only", url: "http://ha.local/lovelace/0", virtualConsole });
    load(window, cardUrl);
    const listeners = [];
    const connection = {
      version,
      addEventListener: (type, fn) => type === "ready" && listeners.push(fn),
      removeEventListener: (type, fn) => listeners.includes(fn) && listeners.splice(listeners.indexOf(fn), 1),
      sendMessagePromise: async (msg) => { ck("version WS type", msg.type === "valve_watch/version"); return { version: connection.version }; },
    };
    before?.(window);
    const els = Array.from({ length: cards }, () => {
      const el = window.document.createElement("valve-watch-card");
      el.setConfig({ type: "x", show_timeline: false });
      el.hass = { ...data, connection };
      window.document.body.appendChild(el);
      return el;
    });
    await wait(20);
    const bar = (el = els[0]) => el.shadowRoot.querySelector("ha-card > .upd");
    return { window, el: els[0], els, connection, bar, shown: (el) => !bar(el).hidden, reconnect: async () => { listeners.forEach((fn) => fn()); await wait(20); }, reloads: () => reloads };
  };

  let p = await open({ version: fallback, cards: 2 });
  ck("same version -> no notice", !p.shown());
  p.connection.version = "99.0.0";
  await p.reconnect();
  ck("newer version after reconnect -> notice on every card", p.els.every((el) => p.shown(el)));
  ck("notice in German", p.bar().textContent === "Neue Version verfügbarNeu laden");
  ck("notice is the first thing on the card", p.bar().parentNode.firstElementChild === p.bar());
  p.window.dispatchEvent(new p.window.CustomEvent("location-changed"));
  await p.reconnect();
  ck("never reloads by itself", p.reloads() === 0);
  p.el.setConfig({ type: "x", show_timeline: false, design: "modern" });
  ck("notice stays when the card is drawn again", p.shown() && p.el.shadowRoot.querySelectorAll(".upd").length === 1);
  p.el.hass = { ...hass("en"), connection: p.connection };
  ck("notice follows the language", p.bar().textContent === "New version availableReload");
  p.bar().querySelector("button").click();
  ck("the button reloads the page once", p.reloads() === 1);

  p = await open({ version: fallback, cards: 2 });
  p.els[1].remove(); // hidden by a visibility condition
  p.connection.version = "99.0.0";
  await p.reconnect();
  p.window.document.body.appendChild(p.els[1]);
  ck("a hidden card shows the notice once it is visible", p.shown(p.els[1]));

  p = await open({ version: "99.0.0", data: { ...hass("en"), states: {} } });
  ck("notice also without data", p.shown() && !!p.el.shadowRoot.querySelector(".empty"));

  const noReadings = async (m) => (m.type === "valve_watch/usage" ? { reading: null } : { readings: [] });
  p = await open({ version: fallback, data: { ...hass("de"), callWS: noReadings } });
  p.el.shadowRoot.querySelector(".u-meters").click();
  await wait(10);
  const typing = p.el.shadowRoot.querySelector("input");
  typing.focus();
  typing.value = "4711";
  p.connection.version = "99.0.0";
  await p.reconnect();
  ck("notice while typing a reading, the input stays", p.shown() && p.el.shadowRoot.activeElement === typing && typing.value === "4711");

  p = await open({ version: "5.0.0", cardUrl: `${CARD_URL}?v=5.0.0-abcd1234` });
  ck("version comes from the address", !p.shown());
  p = await open({ version: "5.0.1", cardUrl: `${CARD_URL}?v=5.0.0-abcd1234` });
  ck("older address -> notice", p.shown());
  p = await open({ version: fallback, cardUrl: `${CARD_URL}?v=2` });
  ck("foreign address -> fallback version", !p.shown());
  p = await open({ version: "99.0.0", before: (win) => load(win, `${CARD_URL}?v=manual`) });
  ck("loaded twice -> one card in the picker, one notice", p.window.customCards.length === 1 && p.el.shadowRoot.querySelectorAll(".upd").length === 1 && p.shown());
  p = await open({ version: "0.0.9" });
  ck("older version -> no notice", !p.shown());
  ck("location.reload() only in the button", src.split("location.reload(").length === 2 && src.includes('button.addEventListener("click", () => location.reload());'));

  // ---- texts in all languages
  {
    const TEXT = makeWindow().eval(`(() => {${src.replaceAll("import.meta.url", '""')}\nreturn TEXT; })()`);
    const kinds = (lang) => JSON.stringify(Object.keys(TEXT[lang]).sort().map((k) => [k, typeof TEXT[lang][k]]));
    ck("same texts in German and English", kinds("de") === kinds("en"));
    ck("no empty text", Object.values(TEXT).every((t) => Object.values(t).every(Boolean)));
    const keys = [
      ...["auto", "classic", "modern"].map((k) => "ed_design_" + k),
      ...["default", "valve", "name", "room", "manual"].map((k) => "ed_sort_" + k),
      ...["room", "manual", "setup", "valve", "name"].map((k) => "sort_" + k),
      ...["now", "usage", "water", "year"].map((k) => "tab_" + k),
      ...["day", "week", "month"].map((k) => "period_" + k),
      ...["offline", "window_open", "controller_stuck", "no_rise", "battery_low", "heat", "warm", "cold"].map((k) => "w_" + k),
    ];
    ck("a text for every option and warning", keys.every((k) => TEXT.de[k] && TEXT.en[k]) || console.log(keys.filter((k) => !TEXT.de[k])));

    // the card picker reads the description when it opens
    const win = makeWindow();
    const app = win.document.body.appendChild(win.document.createElement("home-assistant"));
    const described = (language) => { app.hass = { language }; return win.customCards[0].description; };
    ck("card picker speaks the language of Home Assistant", described("de") === TEXT.de.description && described("en") === TEXT.en.description);
  }

  // ---- registers only once Home Assistant is up
  const early = new JSDOM("<!doctype html><body><home-assistant></home-assistant></body>", { runScripts: "outside-only", pretendToBeVisual: true }).window;
  load(early);
  ck("waits for <home-assistant>", !early.customElements.get("valve-watch-card"));
  early.customElements.define("home-assistant", class extends early.HTMLElement {});
  await wait(20);
  ck("then registers card, editor and picker entry", !!early.customElements.get("valve-watch-card") && !!early.customElements.get("valve-watch-card-editor") && early.customCards.length === 1);

  // ---- history after a restart of Home Assistant
  const hw = makeWindow();
  const ready = new Set();
  const connection = {
    addEventListener: (t, f) => t === "ready" && ready.add(f),
    removeEventListener: (t, f) => ready.delete(f),
    sendMessagePromise: async () => ({ version: fallback }),
  };
  let calls = 0;
  let broken = false;
  const good = hass("de").callWS;
  const live = { ...hass("de"), connection, callWS: async (m) => { calls++; if (broken) throw new Error("unknown_command"); return good(m); } };
  const hc = hw.document.createElement("valve-watch-card");
  hc.setConfig({});
  hw.document.body.appendChild(hc);
  hc.hass = live;
  await wait(20);
  const strip = () => !!hc.shadowRoot.querySelector(".strip");
  hc.shadowRoot.querySelector(".head").click(); // the history is in the details
  ck("history loaded", calls === 1 && strip());
  broken = true;
  ready.forEach((f) => f());
  await wait(20);
  ck("reconnect -> history asked again", calls === 2);
  ck("failed request keeps the old history", strip());
  broken = false;
  await wait(5100);
  ck("retry after 5 s", calls === 3 && strip());
  hc.hass = { ...live, states: {} };
  hc.hass = live;
  await wait(20);
  ck("integration back -> history asked again", calls === 4);
  hc.remove();
  ck("removed card stops listening", ![...ready].includes(hc._onReady));

  // ---- loader in the dashboard resources: asks for the card until it is there
  const py = fs.readFileSync(require("path").join(__dirname, "../../custom_components/valve_watch/resource.py"), "utf8");
  const script = /_SCRIPT = f"""([\s\S]*?)"""/.exec(py)[1].replace("{MARKER}", "valve-watch-loader").replace("{LOADER_URL}", "/api/valve_watch/card.js");
  const asked = [];
  new Function("location", "setTimeout", "fake", script.replace("import(", "fake("))(
    { origin: "http://ha.local" }, (f) => setTimeout(f, 1), async (url) => { asked.push(url); if (asked.length < 3) throw new Error("404"); });
  await wait(30);
  ck("loader retries with a new address until it works", asked.join(" ") === ["", "?try=1", "?try=2"].map((q) => "http://ha.local/api/valve_watch/card.js" + q).join(" "));

  // ---- consumption view
  const uw = makeWindow();
  const values = (kwh, cost) => ({ kwh, cost, heat_min: 600, hidden_min: 60, rooms: { a: { kwh: kwh * 0.75, cost: cost && cost * 0.75 }, b: { kwh: kwh * 0.25, cost: cost && cost * 0.25 } }, previous_kwh: null, change: null, change_weather: null });
  const usage = {
    periods: { day: { ...values(4, 0.48), previous_kwh: 5 }, week: { ...values(40, 4.8), change: -12, change_weather: 3 }, month: values(120, 14.4) },
    chart: [{ date: "2026-01-14", kwh: null, temp: null }, { date: "2026-01-15", kwh: 4, temp: 2.5 }],
    tips: [{ code: "top", room: "a", percent: 70 }], rooms: [{ key: "a", name: "Büro<b>", sized: true }, { key: "b", name: "Flur", sized: false }],
    calibrated: false, price: 0.12, fixed_per_year: 240, reading: { kwh: 5000, ts: "2026-01-10T10:00:00+00:00" }, reading_entity: "number.meter",
  };
  const services = [];
  const saves = [];
  const uhass = { ...hass("de"), callWS: async (m) => {
    if (m.type === "valve_watch/usage") return usage;
    if (m.type !== "valve_watch/save_reading") return {};
    saves.push(m);
    return m.value > 100000 && !m.confirmed ? { saved: false, doubt: { last: 5000, more: m.value - 5000, suggestion: m.value / 100 } } : { saved: true };
  }, callService: async (...a) => services.push(a) };
  const uc = uw.document.createElement("valve-watch-card");
  uw.document.body.appendChild(uc);
  uc.setConfig({ view: "usage" });
  uc.hass = uhass;
  await wait(30);
  const uq = (s) => uc.shadowRoot.querySelector(s);
  const ut = () => uc.shadowRoot.textContent;
  ck("usage: week with estimate mark", uq(".u-big").textContent.includes("≈ 40 kWh") && uq(".u-big").textContent.includes("4,80"));
  ck("usage: comparison", uq(".u-compare").textContent.includes("−12 % zur Vorwoche") && !ut().includes("+3 %"));
  ck("usage: room names escaped", !uq(".u b b") && ut().includes("Büro<b>") && ut().includes("30 kWh · 3,60"));
  ck("usage: hints closed", !ut().includes("der Wärme") && ut().includes("2 Tipps") && !uq("input"));
  uq('[data-fold="tips"]').click();
  uq('[data-fold="usage"]').click();
  ck("usage: hints and more open", ut().includes("70 % der Wärme") && ut().includes("Heizkörpergrößen") && ut().includes("+3 %"));
  ck("usage: two chart bars", uc.shadowRoot.querySelectorAll(".u-chart b").length === 2);
  uq('[data-period="month"]').click();
  ck("usage: month shows fixed costs", ut().includes("Grundkosten") && ut().includes("20,00"));
  uq(".u-meters").click(); await wait(10);
  ck("meters: one page with the last reading", ut().includes("Zuletzt 5.000 kWh") && uc.shadowRoot.querySelectorAll(".u-meter").length === 1);
  const type = (v) => { const i = uq(".u-meter input"); i.value = v; i.dispatchEvent(new uw.Event("input")); };
  type("4.000");
  uq(".u-meter input").focus();
  uc.hass = { ...uhass, states: { ...uhass.states, "sensor.valve_watch_heating_rooms": { state: "1", attributes: uhass.states["sensor.valve_watch_heating_rooms"].attributes } } };
  ck("usage: typing survives an update", uq(".u-meter input").value === "4.000" && uc.shadowRoot.activeElement === uq(".u-meter input"));
  type("4999"); uq(".u-save").click(); await wait(10);
  ck("usage: lower reading refused", saves.length === 0 && ut().includes("Kleiner als der letzte Stand"));
  type("5.012,5 kWh"); uq(".u-save").click(); await wait(10);
  ck("usage: reading saved", saves.length === 1 && saves[0].meter === "heat" && saves[0].value === 5012.5 && !saves[0].confirmed);
  type("501250"); uq(".u-save").click(); await wait(10);
  ck("doubt: asked and input kept", ut().includes("Fehlt das Komma?") && uq(".u-meter input").value === "501250" && uc.shadowRoot.querySelectorAll(".u-doubt button").length === 2);
  type("501251");
  ck("doubt: gone once the value changes", !uq(".u-doubt"));
  uq(".u-save").click(); await wait(10);
  uq(".u-doubt button").click(); await wait(10);
  ck("doubt: suggestion saved", saves.at(-1).value === 5012.51 && saves.at(-1).confirmed && !uq(".u-doubt") && uq(".u-meter input").value === "" && ut().includes("Gespeichert"));
  type("501250"); uq(".u-save").click(); await wait(10);
  uc.shadowRoot.querySelectorAll(".u-doubt button")[1].click(); await wait(10);
  ck("doubt: typed value saved after confirming", saves.at(-1).value === 501250 && saves.at(-1).confirmed && !uq(".u-doubt"));
  uq(".u-close").click();
  uq('[data-view="now"]').click();
  ck("usage: back to the rooms", uc.shadowRoot.querySelectorAll(".room").length === 3 && !uq(".u"));
  uc.setConfig({ show_usage: false, view: "usage" });
  ck("usage: tab can be hidden", !uq(".tabs") && !uq(".u") && !uq(".u-meters"));
  const Parse = uw.customElements.get("valve-watch-card").parseReading;
  ck("readings in both notations", Parse("12.345,5") === 12345.5 && Parse("12,345.5") === 12345.5 && Parse("54321") === 54321 && Parse("abc") === null);

  // ---- water and yearly forecast
  const meter = (amount, cost, m3) => ({ since: "2025-12-31", amount, cost, litres_per_day: 50, per_year: amount * 2, cost_per_year: cost * 2, price: 10,
    reading: { m3, ts: "2026-07-01T10:00:00+00:00" }, reading_entity: "number.water" });
  const yusage = { ...usage,
    water: { meters: { warm: meter(10, 220, 30), cold: meter(20, 200, 70) }, fixed_per_year: 120 },
    year: { year: 2026, parts: { heat: { cost: 900, from: "2025-12-31", to: "2026-07-01" }, warm: { cost: 440, from: "2025-12-31", to: "2026-07-01" }, cold: null },
            other: 1500, missing: ["cold"], total: null, advances: 2400, balance: null, monthly_needed: null } };
  const overview = uhass.states["sensor.valve_watch_heating_rooms"];
  const fstates = { ...uhass.states, "sensor.valve_watch_heating_rooms": { ...overview, attributes: { ...overview.attributes, features: ["water", "year"] } } };
  const wc = uw.document.createElement("valve-watch-card");
  uw.document.body.appendChild(wc);
  wc.setConfig({ view: "water" });
  const whass = { ...uhass, states: fstates, callWS: async (m) => (m.type === "valve_watch/usage" ? yusage : m.type === "valve_watch/save_reading" ? (saves.push(m), { saved: true }) : {}) };
  wc.hass = whass;
  await wait(30);
  const wq = (s) => wc.shadowRoot.querySelector(s);
  const wt = () => wc.shadowRoot.textContent;
  ck("water: four tabs", wc.shadowRoot.querySelectorAll(".tabs button").length === 4);
  ck("water: one box per meter", wc.shadowRoot.querySelectorAll(".u-big").length === 2 && wq(".u-big").textContent.includes("10 m³") && wq(".u-big").textContent.includes("220,00"));
  wq('[data-fold="water"]').click();
  ck("water: per meter and fixed costs", wt().includes("Warmwasser") && wt().includes("Kaltwasser") && wt().includes("50 Liter am Tag") && wt().includes("120,00"));
  wq(".u-meters").click(); await wait(10);
  ck("meters: all three on one page, one button", wc.shadowRoot.querySelectorAll(".u-meter").length === 3 && wc.shadowRoot.querySelectorAll(".u-save").length === 1);
  const cold = () => wq('[data-meter="cold"]');
  cold().querySelector("input").value = "71,5 m³";
  cold().querySelector("input").dispatchEvent(new uw.Event("input"));
  const sent = saves.length;
  wq(".u-save").click(); await wait(10);
  ck("water: cold reading saved", saves.length === sent + 1 && saves[sent].meter === "cold" && saves[sent].value === 71.5);
  wq(".u-close").click();
  wq('[data-view="year"]').click(); await wait(10);
  ck("year: no balance while a part is missing", !wq(".u-big") && wt().includes("Noch nicht berechenbar: Kaltwasser"));
  Object.assign(yusage.year, { parts: { ...yusage.year.parts, cold: { cost: 400, from: "2025-12-31", to: "2026-07-01" } }, missing: [], total: 3240, balance: 840, monthly_needed: 270 });
  wc._usageAt = 0; wc.hass = whass; await wait(30);
  ck("year: additional payment", wq(".u-big").textContent.includes("840") && wt().includes("Nachzahlung") && wt().includes("270"));
  yusage.year.balance = -100; wc._usageAt = 0; wc.hass = whass; await wait(30);
  ck("year: credit", wt().includes("Guthaben") && wq(".u-big").textContent.includes("100"));
  wc.hass = { ...whass, states: uhass.states };
  ck("water and year vanish when switched off", wc.shadowRoot.querySelectorAll(".tabs button").length === 2 && !wq(".u"));

  // ---- log of all readings
  const lw = uw.document.createElement("valve-watch-card");
  uw.document.body.appendChild(lw);
  lw.setConfig({ view: "usage" });
  const rows = [
    { ts: "2026-07-01T10:00:00+00:00", meter: "warm", value: 30.5, source: "manual", deleted: "2026-07-02T10:00:00+00:00" },
    { ts: "2025-12-31", meter: "heat", value: 1000, source: "bill" },
  ];
  lw.hass = { ...uhass, callWS: async (m) => (m.type === "valve_watch/usage" ? usage : m.type === "valve_watch/readings" ? { readings: rows } : {}) };
  await wait(30);
  lw.shadowRoot.querySelector(".u-meters").click(); await wait(10);
  lw.shadowRoot.querySelector(".u-log-toggle").click(); await wait(10);
  const lt = lw.shadowRoot.querySelector(".u-log").textContent;
  ck("log: both readings with time, deleted marked", lt.includes("30,5 m³") && lt.includes("1.000 kWh") && lt.includes("gelöscht am") && lt.includes("Abrechnung"));
  const csv = lw._csv().split("\r\n");
  ck("log: csv", csv.length === 3 && csv[0].startsWith('"Zähler";"Datum"') && csv[1].includes('"30,5";"m³";"von Hand"') && csv[2].includes('"31.12.2025";""'));
  lw.shadowRoot.querySelector(".u-log-toggle").click();
  ck("log: closes again", !lw.shadowRoot.querySelector(".u-log"));

  // ---- photos of the meter
  const pw = uw.document.createElement("valve-watch-card");
  uw.document.body.appendChild(pw);
  pw.setConfig({ view: "usage" });
  const log = [{ ts: "2026-07-01T10:00:00+00:00", meter: "heat", value: 6000, source: "manual" }];
  const posted = [];
  uw.URL.createObjectURL = () => "blob:photo";
  uw.URL.revokeObjectURL = () => {};
  let answer = true;
  const phass = { ...uhass,
    callWS: async (m) => (m.type === "valve_watch/usage" ? usage : m.type === "valve_watch/readings" ? { readings: log } : m.type === "valve_watch/save_reading" ? { saved: true } : {}),
    fetchWithAuth: async (path, init) => { posted.push([path, init?.body]); return { ok: answer, status: answer ? 200 : 500, blob: async () => new uw.Blob(["x"]) }; } };
  pw.hass = phass;
  await wait(30);
  const pq = (s) => pw.shadowRoot.querySelector(s);
  pq(".u-meters").click(); await wait(10);
  const file = new uw.File(["x"], "zaehler.jpg", { type: "image/jpeg" });
  const choose = () => { Object.defineProperty(pw._picker, "files", { value: [file], configurable: true }); pw._picker.onchange(); };
  pq(".u-photo").click();
  ck("photo: picker outside the shadow root", pw._picker.parentNode === pw && pw._picker.accept === "image/*");
  choose();
  ck("photo: chosen photo is marked", pq(".u-photo").classList.contains("on"));
  const input = pq(".u-meter input");
  input.value = "6000"; input.dispatchEvent(new uw.Event("input"));
  pq(".u-save").click(); await wait(20);
  ck("photo: sent to the new reading", posted.length === 1 && posted[0][0] === "/api/valve_watch/photos?meter=heat&ts=2026-07-01T10%3A00%3A00%2B00%3A00" && posted[0][1] === file);
  ck("photo: mark gone after saving", !pq(".u-photo").classList.contains("on") && pw.shadowRoot.textContent.includes("Gespeichert"));
  answer = false;
  pq(".u-photo").click(); choose();
  pq(".u-meter input").value = "6000"; pq(".u-meter input").dispatchEvent(new uw.Event("input"));
  pq(".u-save").click(); await wait(20);
  ck("photo: failed upload is told, reading stays", pw.shadowRoot.textContent.includes("Stand gespeichert, das Foto nicht"));
  answer = true;
  pq(".u-log-toggle").click(); await wait(10);
  pq(".u-photo-add").click(); choose(); await wait(20);
  ck("photo: added from the list", posted.length === 3 && posted[2][0].includes("meter=heat"));
  log[0].photos = [{ file: "2026-07-01_100000_heat_ab.jpg", added: "2026-07-03T08:00:00+00:00", sha256: "ab" }];
  await pw._loadLog();
  ck("photo: later photo is dated", pq(".u-log").textContent.includes("Foto vom 3.7.2026") && pq(".u-photo-show").textContent.trim() === "Foto ansehen");
  ck("photo: csv names the file", pw._csv().split("\r\n")[1].endsWith('"2026-07-01_100000_heat_ab.jpg"'));
  pq(".u-photo-show").click(); await wait(20);
  ck("photo: shown through the login", posted[3][0] === "/api/valve_watch/photos/2026-07-01_100000_heat_ab.jpg" && pq(".u-view img").src === "blob:photo");
  pq(".u-photo-close").click();
  ck("photo: closes", !pq(".u-view"));

  // ---- sorting
  const sw = makeWindow();
  const list = [
    room({ key: "kueche", name: "Küche", area: "Küche" }),
    room({ key: "couch", name: "Couch", area: "Wohnzimmer" }),
    room({ key: "flur", name: "Flur", area: null }),
    room({ key: "buro", name: "Büro", area: "Buero" }),
    room({ key: "wohn", name: "Wohnzimmer", area: "Wohnzimmer" }),
  ];
  const sent2 = [];
  let fail = false;
  const shass = (view) => {
    const h = hass("de", list);
    h.states["sensor.valve_watch_heating_rooms"].attributes.view = view;
    h.states["sensor.valve_watch_heating_rooms"].attributes.meters_due = ["heat"];
    h.callWS = async (m) => { if (m.type !== "valve_watch/set_view") return {}; if (fail) throw new Error("down"); sent2.push(m); return null; };
    return h;
  };
  const sc = sw.document.createElement("valve-watch-card");
  sw.document.body.appendChild(sc);
  sc.setConfig({ show_timeline: false });
  sc.hass = shass({ sort: "room", order: [] });
  const sq = (s) => sc.shadowRoot.querySelector(s);
  const names = () => [...sc.shadowRoot.querySelectorAll(".name")].map((e) => e.textContent.trim()).join();
  ck("by room: areas in order, without area last", names() === "Büro,Küche,Couch,Wohnzimmer,Flur");
  ck("by room: one box per area, named if it holds more", sc.shadowRoot.querySelectorAll(".g").length === 4 && sc.shadowRoot.querySelectorAll(".gh").length === 1 && sq(".gh").textContent === "Wohnzimmer");
  ck("meters button marks a due reading", sq(".u-meters").classList.contains("due"));
  sq(".u-sortmenu").click();
  ck("five ways to sort", sc.shadowRoot.querySelectorAll(".u-sort").length === 5);
  sq('[data-sort="manual"]').click(); await wait(10);
  ck("own order: starts with what is shown, with handles", sent2[0].sort === "manual" && sent2[0].order.join() === "buro,kueche,couch,wohn,flur" && sc.shadowRoot.querySelectorAll(".handle").length === 5 && !sq(".tabs"));
  const key = (k) => sq(`.room[data-key="kueche"] .handle`).dispatchEvent(new sw.KeyboardEvent("keydown", { key: k, bubbles: true }));
  key("ArrowUp"); await wait(10);
  ck("own order: arrow key moves", names() === "Küche,Büro,Couch,Wohnzimmer,Flur" && sent2[1].order[0] === "kueche");
  // drag: the boxes are 50 px high here
  const place = () => sc.shadowRoot.querySelectorAll(".g").forEach((g) => (g.getBoundingClientRect = () => ({ top: [...g.parentNode.children].indexOf(g) * 50, height: 50 })));
  place();
  const pointer = (target, type, y) => { const e = new sw.MouseEvent(type, { bubbles: true, cancelable: true, clientY: y }); e.pointerId = 1; target.dispatchEvent(e); };
  pointer(sq('.room[data-key="flur"] .handle'), "pointerdown", 225);
  pointer(sw, "pointermove", 10);
  sc.hass = shass({ sort: "manual", order: ["buro"] });
  ck("own order: an update does not disturb dragging", names().startsWith("Flur,"));
  sc.hass = shass({ sort: "manual", order: sent2[1].order });
  pointer(sw, "pointerup", 10); await wait(10);
  ck("own order: drag to the top", names() === "Flur,Küche,Büro,Couch,Wohnzimmer" && sent2[2].order.join() === "flur,kueche,buro,couch,wohn");
  sq(".u-done").click();
  ck("own order: done", !sq(".handle") && !!sq(".u-reorder"));
  sc.hass = shass({ sort: "manual", order: sent2[2].order }); // Home Assistant reports it back
  sc.hass = shass({ sort: "manual", order: ["wohn", "flur"] });
  ck("own order from another device, new radiators at the end", names() === "Wohnzimmer,Flur,Küche,Couch,Büro");
  fail = true;
  sq(".u-sortmenu").click();
  sq('[data-sort="name"]').click(); await wait(10);
  ck("sorting not saved -> old order and a note", names().startsWith("Wohnzimmer") && sc.shadowRoot.textContent.includes("nicht gespeichert"));
  sc.setConfig({ sort: "name", show_timeline: false });
  ck("sorting from the card options wins, no button", names().startsWith("Büro") && !sq(".u-sortmenu"));

  console.log(fails ? `\n${fails} FEHLER` : "\nALLE OK");
  process.exit(fails ? 1 : 0);
})();
