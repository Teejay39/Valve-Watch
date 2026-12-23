/*
 * Valve Watch card - shows how much each radiator really heats.
 * Plain web component, no dependencies. Part of the Valve Watch integration.
 */

/* Comes from the address the card was loaded from (?v=<version>-<hash>), so it cannot get out of sync.
 * The fallback is for other addresses and must match VERSION in const.py (a test checks that). */
const FALLBACK_VERSION = "0.2.1";
const VERSION = /[?&]v=(\d+\.\d+\.\d+)-/.exec(import.meta.url)?.[1] ?? FALLBACK_VERSION;

/* ---------------------------------------------------------------- reload after an update
 * An open page (e.g. a wall tablet) keeps the old card. After every (re)connect the card asks for the
 * version of the integration. If that is newer, the page reloads once, as soon as nobody is disturbed. */
const RELOAD_KEY = "valve-watch-reloaded-for";
const liveCards = new Set(); // cards that are on the page right now
let watchedConnection = null;
let versionTimer = null;
let reloadTimer = null;
let lastInput = 0;
for (const type of ["pointerdown", "keydown"]) {
  window.addEventListener(type, () => (lastInput = Date.now()), { capture: true, passive: true });
}

function isNewer(a, b) {
  const [x, y] = [a, b].map((v) => String(v || "").split(".").map((n) => parseInt(n, 10) || 0));
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0);
  }
  return false;
}

/** Already reloaded for this version? Without storage never reload, it could loop forever. */
function reloadTried(version) {
  try {
    return sessionStorage.getItem(RELOAD_KEY) === version;
  } catch (err) {
    return true;
  }
}

/** Someone is using the page, typing, has a dialog open or edits the dashboard. */
function reloadDisturbs() {
  if (![...liveCards].some((card) => card.isConnected)) return true; // another page, e.g. settings
  if (Date.now() - lastInput < 10000) return true;
  if (new URLSearchParams(location.search).has("edit") || history.state?.dialog) return true;
  let el = document.activeElement;
  while (el?.shadowRoot?.activeElement) el = el.shadowRoot.activeElement;
  return !!el && (el.isContentEditable || (["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName) && el.type !== "checkbox"));
}

function reloadWhenIdle(version) {
  clearTimeout(reloadTimer);
  if (reloadTried(version)) return;
  if (reloadDisturbs()) {
    reloadTimer = setTimeout(() => reloadWhenIdle(version), 3000);
    return;
  }
  try {
    sessionStorage.setItem(RELOAD_KEY, version);
  } catch (err) {
    return;
  }
  location.reload();
}

/** While Home Assistant is still starting it does not know the command yet: ask again a bit later. */
async function checkVersion(connection, tries = 60) {
  clearTimeout(versionTimer);
  try {
    const { version } = await connection.sendMessagePromise({ type: "valve_watch/version" });
    if (isNewer(version, VERSION)) reloadWhenIdle(version);
  } catch (err) {
    if (tries > 0) versionTimer = setTimeout(() => checkVersion(connection, tries - 1), 5000);
  }
}

function watchVersion(connection) {
  if (!connection || connection === watchedConnection) return;
  watchedConnection = connection;
  connection.addEventListener("ready", () => checkVersion(connection));
  checkVersion(connection);
}

const TEXT = {
  de: {
    title: "Valve Watch",
    heating_of: (n, t) => `${n} von ${t} heizen`,
    hidden_n: (n) => `${n} unbemerkt`,
    warn_n: (n) => `${n} ${n === 1 ? "Warnung" : "Warnungen"}`,
    all_quiet: "Alles ruhig",
    heating_n: (n) => `${n} ${n === 1 ? "heizt" : "heizen"}`,
    action_heating: "heizt",
    action_idle: "Leerlauf",
    action_off: "aus",
    action_unknown: "unbekannt",
    thermostat_says: "Thermostat",
    valve_open: (p) => `Ventil ${p} % offen`,
    hidden_label: "Heizt trotz Leerlauf",
    valve_real: "Ventil tatsächlich",
    angles: "Winkel",
    angle_values: (o, c) => `öffnen ${o} % · schließen ${c} %`,
    source_heating: (o) => `Öffnungswinkel (${o} %)`,
    source_idle: (c) => `100 − Schließwinkel (${c} %)`,
    source_off: "Thermostat ist aus",
    source_unknown: "Zustand unklar, größerer Wert",
    heat_time: "Heizdauer",
    today: "heute",
    week: "Woche",
    month: "Monat",
    hidden_today: "Unbemerkt heute",
    battery: "Batterie",
    window: "Fenster",
    window_open: "offen",
    window_closed: "zu",
    warnings: "Warnungen",
    since: (s) => `seit ${s}`,
    ago_min: (m) => `${m} min`,
    ago_h: (h, m) => (m ? `${h} h ${m} min` : `${h} h`),
    timeline: (h) => `Ventilöffnung, letzte ${h} h`,
    now: "jetzt",
    hours_ago: (h) => `vor ${h} h`,
    tip_avg: (a) => `Ø ${a} %`,
    tip_hidden: "überwiegend unbemerkt",
    tip_nodata: "keine Daten",
    no_entity:
      "Valve Watch nicht gefunden. Ist die Integration eingerichtet? Sonst in der Karte `entity:` angeben (sensor.valve_watch_heizende_raume o. ä.).",
    w_window_open: "Fenster offen, Ventil auf",
    w_controller_stuck: "Soll erreicht, Ventil bleibt offen. Regler prüfen",
    w_no_rise: "Heizt seit Stunden ohne Temperaturanstieg",
    w_battery_low: "Batterie fast leer",
    w_offline: "Thermostat nicht erreichbar",
    ed_entity: "Valve-Watch-Sensor (optional)",
    ed_title: "Titel",
    ed_hours: "Verlauf in Stunden",
    ed_timeline: "Verlauf anzeigen",
    ed_sort: "Sortierung",
    ed_sort_default: "wie eingerichtet",
    ed_sort_valve: "nach Ventilöffnung",
    ed_sort_name: "nach Name",
    ed_design: "Design",
    ed_design_auto: "wie in den Einstellungen",
    ed_design_classic: "Klassisch",
    ed_design_modern: "Modern",
    description: "Zeigt, wie stark jeder Heizkörper wirklich heizt.",
  },
  en: {
    title: "Valve Watch",
    heating_of: (n, t) => `${n} of ${t} heating`,
    hidden_n: (n) => `${n} hidden`,
    warn_n: (n) => `${n} ${n === 1 ? "warning" : "warnings"}`,
    all_quiet: "All quiet",
    heating_n: (n) => `${n} heating`,
    action_heating: "heating",
    action_idle: "idle",
    action_off: "off",
    action_unknown: "unknown",
    thermostat_says: "Thermostat",
    valve_open: (p) => `valve ${p} % open`,
    hidden_label: "Heating while idle",
    valve_real: "Valve actual",
    angles: "Degrees",
    angle_values: (o, c) => `opening ${o} % · closing ${c} %`,
    source_heating: (o) => `opening degree (${o} %)`,
    source_idle: (c) => `100 − closing degree (${c} %)`,
    source_off: "thermostat is off",
    source_unknown: "state unclear, higher value",
    heat_time: "Heating time",
    today: "today",
    week: "week",
    month: "month",
    hidden_today: "Hidden today",
    battery: "Battery",
    window: "Window",
    window_open: "open",
    window_closed: "closed",
    warnings: "Warnings",
    since: (s) => `for ${s}`,
    ago_min: (m) => `${m} min`,
    ago_h: (h, m) => (m ? `${h} h ${m} min` : `${h} h`),
    timeline: (h) => `Valve opening, last ${h} h`,
    now: "now",
    hours_ago: (h) => `${h} h ago`,
    tip_avg: (a) => `avg ${a} %`,
    tip_hidden: "mostly hidden",
    tip_nodata: "no data",
    no_entity:
      "Valve Watch not found. Is the integration set up? Otherwise set `entity:` in the card (sensor.valve_watch_heating_rooms or similar).",
    w_window_open: "Window open, valve open",
    w_controller_stuck: "Target reached, valve stays open. Check the controller",
    w_no_rise: "Heating for hours without a temperature rise",
    w_battery_low: "Battery almost empty",
    w_offline: "Thermostat unreachable",
    ed_entity: "Valve Watch sensor (optional)",
    ed_title: "Title",
    ed_hours: "History in hours",
    ed_timeline: "Show history",
    ed_sort: "Sorting",
    ed_sort_default: "as set up",
    ed_sort_valve: "by valve opening",
    ed_sort_name: "by name",
    ed_design: "Design",
    ed_design_auto: "as in the settings",
    ed_design_classic: "Classic",
    ed_design_modern: "Modern",
    description: "Shows how much each radiator really heats.",
  },
};

const STYLE = `
  :host {
    --hc-heat: #f47230;
    --hc-hidden: #6a4ce2;
    --hc-warn: var(--warning-color, #ffa600);
    --hc-track: var(--divider-color, rgba(127,127,127,.25));
    display: block;
  }
  :host([dark]) { --hc-heat: #e76624; --hc-hidden: #9887ef; }
  ha-card { padding: 16px; overflow: visible; }
  .top { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 8px 16px; margin-bottom: 4px; }
  h2 { margin: 0; font-size: 1.25rem; font-weight: 500; color: var(--primary-text-color); }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .chip { display: inline-flex; align-items: center; gap: 6px; padding: 2px 10px; border-radius: 999px;
          border: 1px solid var(--hc-track); font-size: .8125rem; color: var(--primary-text-color); white-space: nowrap; }
  .chip i { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .chip.heat i { background: var(--hc-heat); }
  .chip.hidden i { background: var(--hc-hidden); }
  .chip.warn i { background: var(--hc-warn); }
  .chip.quiet i { background: var(--secondary-text-color); opacity: .5; }
  .hint { font-size: .75rem; color: var(--secondary-text-color); margin: 0 0 6px; }
  .room { border-top: 1px solid var(--hc-track); padding: 10px 0 8px; }
  .head { all: unset; box-sizing: border-box; width: 100%; cursor: pointer; display: grid;
          grid-template-columns: 1fr auto auto 20px; align-items: center; gap: 4px 12px; border-radius: 8px; }
  .head:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  .name { font-weight: 500; color: var(--primary-text-color); min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .temps { color: var(--secondary-text-color); font-size: .875rem; white-space: nowrap; }
  .pct { font-variant-numeric: tabular-nums; font-weight: 500; min-width: 3.2em; text-align: right; color: var(--primary-text-color); }
  .chev { --mdc-icon-size: 20px; color: var(--secondary-text-color); transition: transform .15s; }
  .open .chev { transform: rotate(180deg); }
  .warnmark { --mdc-icon-size: 18px; color: var(--hc-warn); vertical-align: -4px; margin-left: 6px; }
  .bar { height: 8px; border-radius: 4px; background: var(--hc-track); margin: 8px 0 6px; overflow: hidden; }
  .bar i { display: block; height: 100%; border-radius: 4px; background: var(--hc-heat); min-width: 0; transition: width .4s; }
  .bar.hidden i { background: var(--hc-hidden); }
  .status { font-size: .8125rem; color: var(--secondary-text-color); display: flex; align-items: center; gap: 6px; }
  .status ha-icon { --mdc-icon-size: 16px; }
  .status.hidden { color: var(--primary-text-color); }
  .status.hidden ha-icon { color: var(--hc-hidden); }
  .strip { display: flex; align-items: flex-end; gap: 2px; height: 24px; margin-top: 6px; }
  .strip b { flex: 1 1 0; min-width: 0; border-radius: 2px 2px 0 0; background: var(--hc-track); height: 2px; }
  .strip b.heat { background: var(--hc-heat); }
  .strip b.hid { background: var(--hc-hidden); }
  .strip b.nodata { opacity: .4; height: 1px; }
  .strip b:hover { outline: 2px solid var(--primary-text-color); outline-offset: 1px; }
  .axis { display: flex; justify-content: space-between; font-size: .6875rem; color: var(--secondary-text-color); margin-top: 2px; }
  .detail { display: none; margin-top: 10px; padding: 10px 12px; border-radius: 10px; background: var(--secondary-background-color, rgba(127,127,127,.08)); }
  .open .detail { display: block; }
  dl { display: grid; grid-template-columns: max-content 1fr; gap: 4px 16px; margin: 0; font-size: .875rem; }
  dt { color: var(--secondary-text-color); }
  dd { margin: 0; color: var(--primary-text-color); }
  .warnlist { margin: 8px 0 0; padding: 0; list-style: none; font-size: .875rem; color: var(--primary-text-color); }
  .warnlist li { display: flex; gap: 8px; align-items: baseline; padding: 2px 0; }
  .warnlist ha-icon { --mdc-icon-size: 16px; color: var(--hc-warn); flex: none; align-self: center; }
  .warnlist small { color: var(--secondary-text-color); }
  .empty { padding: 8px 0; color: var(--secondary-text-color); }
  .tip { position: fixed; z-index: 10; pointer-events: none; padding: 4px 8px; border-radius: 6px; font-size: .75rem;
         background: var(--primary-text-color); color: var(--card-background-color, #fff); white-space: nowrap; display: none; }
  @media (prefers-reduced-motion: reduce) { .bar i, .chev { transition: none; } }
`;

/* Design "Modern": one tile per room. Only added to the card when it is in use, Classic stays as it is. */
const MODERN_STYLE = `
  .vc { container-type: inline-size; }
  .vc .top { flex-wrap: nowrap; align-items: flex-start; margin: 0; }
  .vc h2 { font-weight: 600; }
  .vc .meta { display: block; margin-top: 2px; font-size: .875rem; color: var(--secondary-text-color); }
  .vc .pill { --c: var(--success-color, #43a047); flex: none; padding: 4px 14px; border-radius: 999px; font-size: .875rem; white-space: nowrap;
              color: var(--c); background: color-mix(in srgb, var(--c) 16%, transparent); }
  .vc .pill.warn { --c: var(--error-color, #db4437); }
  .vc .pill.hidden { --c: var(--hc-hidden); }
  .vc .pill.heat { --c: var(--hc-heat); }
  .vc .hint { margin: 12px 0 0; }
  .vc .rooms { display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; align-items: start;
               margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--divider-color); }
  @container (min-width: 700px) { .vc .rooms { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  .vc .room { --c: var(--success-color, #43a047); display: flex; gap: 12px; padding: 12px; border: 0; border-left: 4px solid var(--c);
              border-radius: 12px; background: color-mix(in srgb, var(--primary-text-color) 5%, transparent); }
  .vc .room.heat { --c: var(--hc-heat); }
  .vc .room.hidden { --c: var(--hc-hidden); }
  .vc .room.warn { --c: var(--error-color, #db4437); }
  .vc .room.off { --c: var(--disabled-text-color, #9e9e9e); }
  .vc .ico { flex: none; width: 24px; padding-top: 1px; --mdc-icon-size: 22px; color: var(--secondary-text-color); }
  .vc .body { flex: 1; min-width: 0; }
  .vc .warnmark { color: var(--error-color, #db4437); }
  @container (max-width: 460px) {
    .vc .head { grid-template-columns: minmax(0, 1fr) auto 20px; }
    .vc .name { grid-area: 1 / 1; }
    .vc .temps { grid-area: 2 / 1; }
    .vc .pct { grid-area: 1 / 2; }
    .vc .chev { grid-area: 1 / 3; }
  }
  .vc .bar { height: 6px; }
  .vc .detail { padding: 10px 0 0; border-top: 1px solid var(--divider-color); border-radius: 0; background: none; }
  .vc .warnlist ha-icon { color: var(--error-color, #db4437); }
`;

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

class ValveWatchCard extends HTMLElement {
  constructor() {
    super();
    this._open = new Set();
    this._hist = null;
    this._histAt = 0;
    this._histBusy = false;
    this._histFails = 0;
    this._histTimer = null;
    this._readyOn = null; // connection whose "ready" event the card listens to
    // after a restart of Home Assistant the history on screen is old: ask again
    this._onReady = () => {
      this._histAt = 0;
      this._histFails = 0;
      this._loadHistory();
    };
    this._sig = "";
    this.attachShadow({ mode: "open" });
  }

  // ------------------------------------------------------------------ HA card API
  setConfig(config) {
    this._config = { show_timeline: true, hours: 24, sort: "default", design: "auto", ...config };
    this._sig = "";
    this._render();
  }

  connectedCallback() {
    liveCards.add(this);
    // Back on the page: a reconnect or a retry may have been missed in the meantime
    if (this._hass) {
      this._histAt = 0;
      this._listen();
    }
  }

  disconnectedCallback() {
    liveCards.delete(this);
    clearTimeout(this._histTimer);
    this._readyOn?.removeEventListener("ready", this._onReady);
    this._readyOn = null;
  }

  _listen() {
    const connection = this._hass?.connection;
    if (!this.isConnected || !connection || connection === this._readyOn) return;
    this._readyOn?.removeEventListener("ready", this._onReady);
    connection.addEventListener("ready", this._onReady);
    this._readyOn = connection;
  }

  static getConfigElement() {
    return document.createElement("valve-watch-card-editor");
  }

  static getStubConfig() {
    return { type: "custom:valve-watch-card" };
  }

  getCardSize() {
    const n = (this._data()?.rooms || []).length;
    return 1 + n * 2;
  }

  set hass(hass) {
    this._hass = hass;
    watchVersion(hass.connection);
    this._listen();
    this.toggleAttribute("dark", !!hass.themes?.darkMode);
    const data = this._data();
    const sig = JSON.stringify([data?.state, data?.rooms, data?.design, this._lang()]);
    if (sig !== this._sig) {
      this._sig = sig;
      this._render();
    }
    if (!data) this._histAt = 0; // integration is (re)starting: load again as soon as it is back
    else if (Date.now() - this._histAt > 5 * 60 * 1000) this._loadHistory();
  }

  // ------------------------------------------------------------------ data
  _lang() {
    return (this._hass?.language || "en").toLowerCase().startsWith("de") ? "de" : "en";
  }

  _t() {
    return TEXT[this._lang()];
  }

  _data() {
    const hass = this._hass;
    if (!hass) return null;
    let st = this._config?.entity ? hass.states[this._config.entity] : null;
    if (!st) st = Object.values(hass.states).find((s) => s.attributes?.valve_watch === true);
    if (!st) return null;
    let rooms = (st.attributes.rooms || []).slice();
    if (this._config.sort === "valve") rooms.sort((a, b) => (b.pct ?? -1) - (a.pct ?? -1));
    if (this._config.sort === "name") rooms.sort((a, b) => a.name.localeCompare(b.name, this._lang()));
    return { state: st.state, rooms, total: st.attributes.total_rooms ?? rooms.length, design: st.attributes.card_design };
  }

  /** Chosen for this card (design) or in the settings of the integration ("auto"). */
  _design() {
    const own = this._config?.design;
    if (own === "classic" || own === "modern") return own;
    return this._data()?.design === "modern" ? "modern" : "classic";
  }

  async _loadHistory() {
    if (this._histBusy || this._config?.show_timeline === false || !this._hass?.callWS) return;
    const rooms = this._data()?.rooms || [];
    const ids = [...new Set(rooms.flatMap((r) => [r.valve_entity, r.hidden_entity]).filter(Boolean))];
    if (!ids.length) return;
    this._histBusy = true;
    clearTimeout(this._histTimer);
    const hours = Number(this._config.hours) || 24;
    const end = Date.now();
    const start = end - hours * 3600 * 1000;
    try {
      const res = await this._hass.callWS({
        type: "history/history_during_period",
        start_time: new Date(start).toISOString(),
        end_time: new Date(end).toISOString(),
        entity_ids: ids,
        include_start_time_state: true,
        significant_changes_only: false,
        minimal_response: true,
        no_attributes: true,
      });
      this._hist = { start, end, hours, series: ValveWatchCard.parseHistory(res) };
      this._histAt = Date.now();
      this._histFails = 0;
    } catch (err) {
      // Right after a start the recorder may not answer yet: retry every 5 s (for 5 min), keep the old history
      this._histAt = Date.now();
      if (this.isConnected && ++this._histFails <= 60) this._histTimer = setTimeout(() => this._loadHistory(), 5000);
    } finally {
      this._histBusy = false;
    }
    this._render();
  }

  /** {entity: [{s, lu}|{state, last_updated}]} -> {entity: [{t(ms), v(string)}]} */
  static parseHistory(res) {
    const out = {};
    for (const [id, items] of Object.entries(res || {})) {
      out[id] = (items || [])
        .map((i) => {
          const state = i.s ?? i.state;
          let t = i.lu ?? i.last_updated;
          t = typeof t === "number" ? t * 1000 : Date.parse(t);
          return { t, v: state };
        })
        .filter((i) => Number.isFinite(i.t))
        .sort((a, b) => a.t - b.t);
    }
    return out;
  }

  /** Time-weighted average of a numeric/boolean history series per bucket. */
  static integrate(series, start, end, n, toValue) {
    const size = (end - start) / n;
    const sum = new Array(n).fill(0);
    const cov = new Array(n).fill(0);
    for (let i = 0; i < (series || []).length; i++) {
      const from = Math.max(series[i].t, start);
      const to = Math.min(i + 1 < series.length ? series[i + 1].t : end, end);
      const value = toValue(series[i].v);
      if (to <= from || value === null) continue;
      let b = Math.max(0, Math.floor((from - start) / size));
      for (; b < n; b++) {
        const b0 = start + b * size;
        const b1 = b0 + size;
        if (b0 >= to) break;
        const overlap = Math.min(to, b1) - Math.max(from, b0);
        if (overlap > 0) {
          sum[b] += value * overlap;
          cov[b] += overlap;
        }
      }
    }
    return { sum, cov, size };
  }

  static buckets(valve, hidden, start, end, n) {
    const v = ValveWatchCard.integrate(valve, start, end, n, (s) => {
      const x = parseFloat(s);
      return Number.isFinite(x) ? x : null;
    });
    const h = ValveWatchCard.integrate(hidden, start, end, n, (s) => (s === "on" ? 1 : s === "off" ? 0 : null));
    return v.sum.map((sum, i) => {
      const covered = v.cov[i] > 0;
      const avg = covered ? sum / v.cov[i] : null;
      const share = h.cov[i] > 0 ? h.sum[i] / h.cov[i] : 0;
      return { from: start + i * v.size, to: start + (i + 1) * v.size, avg, hidden: avg > 0 && share >= 0.5 };
    });
  }

  // ------------------------------------------------------------------ formatting
  _num(value, digits = 1) {
    if (value === null || value === undefined) return "–";
    return Number(value).toLocaleString(this._lang(), { maximumFractionDigits: digits });
  }

  _dur(minutes) {
    const t = this._t();
    const m = Math.round(minutes || 0);
    if (m < 60) return t.ago_min(m);
    return t.ago_h(Math.floor(m / 60), m % 60);
  }

  _since(iso) {
    const t = this._t();
    const mins = Math.max(0, Math.round((Date.now() - Date.parse(iso)) / 60000));
    return t.since(this._dur(mins));
  }

  _action(room) {
    const t = this._t();
    if (room.mode === "off") return t.action_off;
    return { heating: t.action_heating, idle: t.action_idle, off: t.action_off }[room.action] || t.action_unknown;
  }

  // ------------------------------------------------------------------ rendering
  _render() {
    if (!this._config) return;
    const t = this._t();
    const data = this._data();
    const modern = !!data && this._design() === "modern";
    let body;
    if (!data) {
      body = `<div class="empty">${esc(t.no_entity)}</div>`;
    } else if (modern) {
      body = this._modernBody(data);
    } else {
      const heating = data.rooms.filter((r) => r.heating).length;
      const hidden = data.rooms.filter((r) => r.hidden).length;
      const warns = data.rooms.reduce((s, r) => s + r.warnings.length, 0);
      const chips = [
        `<span class="chip heat"><i></i>${esc(t.heating_of(heating, data.total))}</span>`,
        hidden ? `<span class="chip hidden"><i></i>${esc(t.hidden_n(hidden))}</span>` : "",
        warns ? `<span class="chip warn"><i></i>${esc(t.warn_n(warns))}</span>` : "",
        !hidden && !warns ? `<span class="chip quiet"><i></i>${esc(t.all_quiet)}</span>` : "",
      ].join("");
      const hint =
        this._config.show_timeline !== false && this._hist
          ? `<p class="hint">${esc(t.timeline(this._hist.hours))}</p>`
          : "";
      body = `<div class="top"><h2>${esc(this._config.title || t.title)}</h2><div class="chips">${chips}</div></div>${hint}${data.rooms
        .map((r) => this._room(r))
        .join("")}`;
    }
    this.shadowRoot.innerHTML = `<style>${STYLE}${modern ? MODERN_STYLE : ""}</style><ha-card>${body}</ha-card><div class="tip"></div>`;
    this._bind();
  }

  _room(r) {
    const open = this._open.has(r.key);
    return `<div class="room ${open ? "open" : ""}" data-key="${esc(r.key)}">
      ${this._roomParts(r, open)}
    </div>`;
  }

  /** Name, valve bar, status, timeline and details of one room, shared by both designs. */
  _roomParts(r, open) {
    const t = this._t();
    const pct = r.pct === null || r.pct === undefined ? null : r.pct;
    const temps = r.current !== null && r.setpoint !== null ? `${this._num(r.current)} → ${this._num(r.setpoint)} °C` : "";
    const warn = r.warnings.length
      ? `<ha-icon class="warnmark" icon="mdi:alert-outline" title="${esc(t.warnings)}"></ha-icon>`
      : "";

    let status;
    if (r.hidden) {
      status = `<div class="status hidden"><ha-icon icon="mdi:eye-off-outline"></ha-icon><span><b>${esc(t.hidden_label)}</b> · ${esc(
        t.thermostat_says
      )}: ${esc(this._action(r))}, ${esc(t.valve_open(pct))}</span></div>`;
    } else {
      status = `<div class="status"><span>${esc(t.thermostat_says)}: ${esc(this._action(r))}${
        r.heating ? " · " + esc(t.valve_open(pct)) : ""
      }</span></div>`;
    }

    return `<button class="head" aria-expanded="${open}" aria-label="${esc(r.name)}">
        <span class="name">${esc(r.name)}${warn}</span>
        <span class="temps">${esc(temps)}</span>
        <span class="pct">${pct === null ? "–" : pct + " %"}</span>
        <ha-icon class="chev" icon="mdi:chevron-down"></ha-icon>
      </button>
      <div class="bar ${r.hidden ? "hidden" : ""}" role="img" aria-label="${esc(t.valve_real)} ${pct ?? "–"} %"><i style="width:${pct ?? 0}%"></i></div>
      ${status}
      ${this._strip(r)}
      <div class="detail">${this._detail(r)}</div>`;
  }

  // ------------------------------------------------------------------ design "Modern"
  _modernBody(data) {
    const t = this._t();
    const heating = data.rooms.filter((r) => r.heating).length;
    const hidden = data.rooms.filter((r) => r.hidden).length;
    const warns = data.rooms.reduce((s, r) => s + r.warnings.length, 0);
    const [state, text] = warns
      ? ["warn", t.warn_n(warns)]
      : hidden
        ? ["hidden", t.hidden_n(hidden)]
        : heating
          ? ["heat", t.heating_n(heating)]
          : ["quiet", t.all_quiet];
    const meta = [t.heating_of(heating, data.total), hidden ? t.hidden_n(hidden) : ""].filter(Boolean).join(" · ");
    const hint =
      this._config.show_timeline !== false && this._hist ? `<p class="hint">${esc(t.timeline(this._hist.hours))}</p>` : "";
    return `<div class="vc"><div class="top"><div><h2>${esc(this._config.title || t.title)}</h2><span class="meta">${esc(meta)}</span></div>
      <span class="pill ${state}">${esc(text)}</span></div>${hint}<div class="rooms">${data.rooms.map((r) => this._tile(r)).join("")}</div></div>`;
  }

  _tile(r) {
    const off = r.mode === "off" || r.available === false;
    const state = r.warnings.length ? "warn" : off ? "off" : r.hidden ? "hidden" : r.heating ? "heat" : "ok";
    const icon = r.available === false ? "mdi:radiator-disabled" : r.mode === "off" ? "mdi:radiator-off" : "mdi:radiator";
    const open = this._open.has(r.key);
    return `<div class="room ${state} ${open ? "open" : ""}" data-key="${esc(r.key)}">
      <ha-icon class="ico" icon="${icon}"></ha-icon>
      <div class="body">${this._roomParts(r, open)}</div>
    </div>`;
  }

  _strip(r) {
    if (this._config.show_timeline === false || !this._hist || !r.valve_entity) return "";
    const t = this._t();
    const h = this._hist;
    const n = 48;
    const series = h.series[r.valve_entity];
    if (!series || !series.length) return "";
    const buckets = ValveWatchCard.buckets(series, h.series[r.hidden_entity] || [], h.start, h.end, n);
    const locale = this._lang();
    const clock = (ms) => new Date(ms).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
    const bars = buckets
      .map((b, i) => {
        const tip =
          `${clock(b.from)}–${clock(b.to)} · ` +
          (b.avg === null ? t.tip_nodata : t.tip_avg(this._num(b.avg, 0)) + (b.hidden ? " · " + t.tip_hidden : ""));
        const height = b.avg === null ? 1 : b.avg > 0 ? Math.max(2, Math.round((b.avg / 100) * 24)) : 2;
        const cls = b.avg === null ? "nodata" : b.avg > 0 ? (b.hidden ? "hid" : "heat") : "";
        return `<b class="${cls}" style="height:${height}px" data-tip="${esc(tip)}"></b>`;
      })
      .join("");
    return `<div class="strip">${bars}</div><div class="axis"><span>${esc(t.hours_ago(h.hours))}</span><span>${esc(t.now)}</span></div>`;
  }

  _detail(r) {
    const t = this._t();
    const source =
      { heating: t.source_heating(r.open_deg), idle: t.source_idle(r.close_deg), off: t.source_off }[r.source] ||
      t.source_unknown;
    const rows = [
      [t.thermostat_says, this._action(r)],
      [t.valve_real, `${r.pct ?? "–"} % <small>(${esc(source)})</small>`],
      [t.angles, esc(t.angle_values(this._num(r.open_deg, 0), this._num(r.close_deg, 0)))],
      [
        t.heat_time,
        `${esc(t.today)} ${esc(this._dur(r.heat_min.day))} · ${esc(t.week)} ${esc(this._dur(r.heat_min.week))} · ${esc(
          t.month
        )} ${esc(this._dur(r.heat_min.month))}`,
      ],
      [t.hidden_today, esc(this._dur(r.hidden_min.day))],
    ];
    if (r.battery !== null && r.battery !== undefined) rows.push([t.battery, `${this._num(r.battery, 0)} %`]);
    if (r.window_open !== null && r.window_open !== undefined)
      rows.push([t.window, esc(r.window_open ? t.window_open : t.window_closed)]);
    const list = rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v}</dd>`).join("");
    const warns = r.warnings.length
      ? `<ul class="warnlist">${r.warnings
          .map(
            (code) =>
              `<li><ha-icon icon="mdi:alert-outline"></ha-icon><span>${esc(t["w_" + code] || code)} <small>${esc(
                r.warning_since?.[code] ? this._since(r.warning_since[code]) : ""
              )}</small></span></li>`
          )
          .join("")}</ul>`
      : "";
    return `<dl>${list}</dl>${warns}`;
  }

  _bind() {
    const root = this.shadowRoot;
    root.querySelectorAll(".head").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.closest(".room").dataset.key;
        if (this._open.has(key)) this._open.delete(key);
        else this._open.add(key);
        this._render();
      });
    });
    const tip = root.querySelector(".tip");
    root.querySelectorAll(".strip b").forEach((bar) => {
      const show = () => {
        const rect = bar.getBoundingClientRect();
        tip.textContent = bar.dataset.tip;
        tip.style.display = "block";
        const w = tip.offsetWidth;
        tip.style.left = `${Math.max(4, Math.min(window.innerWidth - w - 4, rect.left + rect.width / 2 - w / 2))}px`;
        tip.style.top = `${rect.top - tip.offsetHeight - 6}px`;
      };
      bar.addEventListener("mouseenter", show);
      bar.addEventListener("mouseleave", () => (tip.style.display = "none"));
      bar.addEventListener("touchstart", show, { passive: true });
    });
  }
}

class ValveWatchCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._form) this._form.hass = hass;
    else this._render();
  }

  _render() {
    if (!this._config || !this._hass) return;
    const lang = (this._hass.language || "en").toLowerCase().startsWith("de") ? "de" : "en";
    const t = TEXT[lang];
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.addEventListener("value-changed", (ev) => {
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config: ev.detail.value }, bubbles: true, composed: true }));
      });
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.data = { show_timeline: true, hours: 24, sort: "default", design: "auto", ...this._config };
    this._form.schema = [
      { name: "title", selector: { text: {} } },
      { name: "entity", selector: { entity: { domain: "sensor" } } },
      { name: "show_timeline", selector: { boolean: {} } },
      { name: "hours", selector: { number: { min: 6, max: 72, step: 6, mode: "box", unit_of_measurement: "h" } } },
      {
        name: "sort",
        selector: {
          select: {
            mode: "dropdown",
            options: [
              { value: "default", label: t.ed_sort_default },
              { value: "valve", label: t.ed_sort_valve },
              { value: "name", label: t.ed_sort_name },
            ],
          },
        },
      },
      {
        name: "design",
        selector: {
          select: {
            mode: "dropdown",
            options: ["auto", "classic", "modern"].map((value) => ({ value, label: t[`ed_design_${value}`] })),
          },
        },
      },
    ];
    const labels = { design: t.ed_design, title: t.ed_title, entity: t.ed_entity, show_timeline: t.ed_timeline, hours: t.ed_hours, sort: t.ed_sort };
    this._form.computeLabel = (schema) => labels[schema.name] || schema.name;
  }
}

/* Register only once the frontend of Home Assistant is up: while starting it may replace window.customElements
 * with its own registry. An earlier registration would be lost and the dashboard shows "Configuration error". */
function register() {
  if (!customElements.get("valve-watch-card")) customElements.define("valve-watch-card", ValveWatchCard);
  if (!customElements.get("valve-watch-card-editor")) customElements.define("valve-watch-card-editor", ValveWatchCardEditor);
  window.customCards = window.customCards || [];
  if (!window.customCards.some((c) => c.type === "valve-watch-card")) {
    window.customCards.push({
      type: "valve-watch-card",
      name: "Valve Watch",
      description: TEXT.de.description,
      preview: false,
    });
  }
}
// Without <home-assistant> (e.g. Cast) there is nothing to wait for
if (document.querySelector("home-assistant")) customElements.whenDefined("home-assistant").then(register);
else register();

console.info(`%c VALVE-WATCH-CARD %c ${VERSION} `, "color:#fff;background:#f47230;font-weight:700", "color:#f47230;background:#fff");
