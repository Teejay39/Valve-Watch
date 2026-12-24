/*
 * Valve Watch card - shows how much each radiator really heats.
 * Plain web component, no dependencies. Part of the Valve Watch integration.
 */

/* Comes from the address the card was loaded from (?v=<version>-<hash>), so it cannot get out of sync.
 * The fallback is for other addresses and must match VERSION in const.py (a test checks that). */
const FALLBACK_VERSION = "0.6.0";
const VERSION = /[?&]v=(\d+\.\d+\.\d+)-/.exec(import.meta.url)?.[1] ?? FALLBACK_VERSION;

/* ---------------------------------------------------------------- reload after an update
 * An open page (e.g. a wall tablet) keeps the old card. After every (re)connect the card asks for the
 * version of the integration. If that is newer, the page reloads once, as soon as nobody is disturbed:
 * on the next page change, or after a short pause on the dashboard. */
const RELOAD_KEY = "valve-watch-reloaded-for";
const liveCards = new Set(); // cards that are on the page right now
let watchedConnection = null;
let versionTimer = null;
let reloadTimer = null;
let pendingVersion = null; // newer version the page still has to reload for
let busyUntil = 0;
// Typing needs a longer pause than a tap, otherwise somebody who is just looking around would never get the new card
for (const [type, pause] of [["pointerdown", 2000], ["keydown", 10000]]) {
  window.addEventListener(type, () => (busyUntil = Math.max(busyUntil, Date.now() + pause)), { capture: true, passive: true });
}
// Changing the page is the best moment: nothing is in progress. Home Assistant fires this event on every navigation
window.addEventListener("location-changed", () => {
  if (pendingVersion) setTimeout(() => reloadWhenIdle(pendingVersion, true));
});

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
function reloadDisturbs(navigated) {
  if (!navigated) {
    if (![...liveCards].some((card) => card.isConnected)) return true; // another page, e.g. settings
    if (Date.now() < busyUntil) return true;
  }
  if (new URLSearchParams(location.search).has("edit") || history.state?.dialog) return true;
  let el = document.activeElement;
  while (el?.shadowRoot?.activeElement) el = el.shadowRoot.activeElement;
  return !!el && (el.isContentEditable || (["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName) && el.type !== "checkbox"));
}

function reloadWhenIdle(version, navigated = false) {
  clearTimeout(reloadTimer);
  if (reloadTried(version)) return;
  pendingVersion = version;
  if (reloadDisturbs(navigated)) {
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
    tab_now: "Jetzt",
    tab_usage: "Verbrauch",
    tab_water: "Wasser",
    tab_year: "Jahr",
    w_warm: "Warmwasser",
    w_cold: "Kaltwasser",
    w_heat: "Heizung",
    w_other: "Übrige Nebenkosten",
    since_date: (d) => `seit ${d}`,
    per_day: (v) => `${v} Liter am Tag`,
    per_year: (v) => `Aufs Jahr: etwa ${v}`,
    water_total: "Seit dem ersten Zählerstand",
    water_fixed: (v) => `zuzüglich Grundkosten, ${v} im Jahr`,
    water_need: "Für den Verbrauch braucht es zwei Zählerstände.",
    year_pay: (y) => `${y}: voraussichtliche Nachzahlung`,
    year_credit: (y) => `${y}: voraussichtliches Guthaben`,
    year_open: (y) => `Prognose ${y}`,
    log_show: "Alle Zählerstände",
    log_hide: "Zählerstände ausblenden",
    log_csv: "Als Datei speichern (CSV)",
    log_empty: "Noch keine Zählerstände",
    log_deleted: (d) => `gelöscht am ${d}`,
    log_manual: "von Hand",
    log_sensor: "Sensor",
    log_bill: "Abrechnung",
    log_head: ["Zähler", "Datum", "Uhrzeit", "Stand", "Einheit", "Quelle", "Gelöscht am", "Fotos"],
    year_total: "Erwartete Kosten",
    year_advances: "Vorauszahlungen",
    year_needed: (v) => `Passend wären ${v} im Monat.`,
    year_missing: (list) => `Noch nicht berechenbar: ${list}. Nötig sind der Preis in den Einstellungen und zwei Zählerstände mit genug Abstand (Heizung: einige Wochen Heizzeit, Wasser: 30 Tage).`,
    year_basis: (list) => `Hochgerechnet aus den Zählerständen: ${list}.`,
    year_note: "Eine Schätzung. Die echte Abrechnung hängt auch von den Preisen und den anderen Mietern ab.",
    period_day: "Heute",
    period_week: "Woche",
    period_month: "Monat",
    yesterday: (v) => `Gestern: ${v}`,
    vs_week: (p) => `Bis gestern ${p} % zur Vorwoche`,
    vs_month: (p) => `Bis gestern ${p} % zum Vormonat`,
    weather_adj: (p) => `wetterbereinigt ${p} %`,
    heated: (d) => `Heizzeit aller Räume: ${d}`,
    fixed: (v) => `zuzüglich Grundkosten, etwa ${v} im Monat`,
    chart_title: "Letzte 14 Tage (kWh)",
    outdoor: (t) => `außen Ø ${t} °C`,
    by_room: "Nach Räumen",
    tips: "Tipps",
    tip_room_hidden: (r, p) => `${r}: ${p} % der Heizzeit unbemerkt. Schließwinkel prüfen.`,
    tip_room_top: (r, p) => `${r} braucht ${p} % der Wärme.`,
    tip_more: (p) => `Auch wetterbereinigt ${p} % mehr als in den 7 Tagen davor.`,
    tip_sizes: "Für eine bessere Verteilung die Heizkörpergrößen in den Einstellungen eintragen.",
    meter: "Zählerstand",
    meter_last: (v, d) => `Zuletzt ${v} am ${d}`,
    meter_none: "Noch kein Zählerstand",
    meter_save: "Speichern",
    meter_saved: "Gespeichert",
    meter_low: "Kleiner als der letzte Stand",
    meter_bad: "Bitte eine Zahl eingeben",
    meter_photo_failed: "Stand gespeichert, das Foto nicht. Unter „Alle Zählerstände“ noch einmal hinzufügen.",
    photo_failed: "Das Foto wurde nicht gespeichert.",
    photo_big: "Das Foto ist größer als 15 MB.",
    photo: "Foto",
    photo_add: "Foto hinzufügen",
    photo_show: (n) => `Foto ${n} ansehen`,
    photo_close: "Foto schließen",
    photo_save: "Foto speichern",
    photo_added: (d) => `Foto vom ${d}`,
    rough: "Grob geschätzt. Genauer wird es mit zwei Zählerständen im Abstand von ein paar Tagen Heizen.",
    loading: "Lädt …",
    ed_view: "Startansicht",
    ed_usage: "Reiter anzeigen",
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
    tab_now: "Now",
    tab_usage: "Consumption",
    tab_water: "Water",
    tab_year: "Year",
    w_warm: "Warm water",
    w_cold: "Cold water",
    w_heat: "Heating",
    w_other: "Other costs",
    since_date: (d) => `since ${d}`,
    per_day: (v) => `${v} litres a day`,
    per_year: (v) => `Per year: about ${v}`,
    water_total: "Since the first reading",
    water_fixed: (v) => `plus fixed costs, ${v} per year`,
    water_need: "Two meter readings are needed to show the use.",
    year_pay: (y) => `${y}: expected additional payment`,
    year_credit: (y) => `${y}: expected credit`,
    year_open: (y) => `Forecast ${y}`,
    log_show: "All meter readings",
    log_hide: "Hide meter readings",
    log_csv: "Save as file (CSV)",
    log_empty: "No meter readings yet",
    log_deleted: (d) => `deleted on ${d}`,
    log_manual: "typed",
    log_sensor: "sensor",
    log_bill: "bill",
    log_head: ["Meter", "Date", "Time", "Reading", "Unit", "Source", "Deleted on", "Photos"],
    year_total: "Expected costs",
    year_advances: "Advance payments",
    year_needed: (v) => `${v} a month would cover it.`,
    year_missing: (list) => `Cannot be told yet: ${list}. This needs the price in the settings and two meter readings far enough apart (heating: some weeks of heating, water: 30 days).`,
    year_basis: (list) => `Projected from the meter readings: ${list}.`,
    year_note: "An estimate. The real bill also depends on prices and on the other tenants.",
    period_day: "Today",
    period_week: "Week",
    period_month: "Month",
    yesterday: (v) => `Yesterday: ${v}`,
    vs_week: (p) => `Up to yesterday ${p} % vs. last week`,
    vs_month: (p) => `Up to yesterday ${p} % vs. last month`,
    weather_adj: (p) => `weather adjusted ${p} %`,
    heated: (d) => `Heating time of all rooms: ${d}`,
    fixed: (v) => `plus fixed costs, about ${v} per month`,
    chart_title: "Last 14 days (kWh)",
    outdoor: (t) => `outdoors avg ${t} °C`,
    by_room: "By room",
    tips: "Hints",
    tip_room_hidden: (r, p) => `${r}: ${p} % of the heating time unnoticed. Check the closing degree.`,
    tip_room_top: (r, p) => `${r} takes ${p} % of the heat.`,
    tip_more: (p) => `Even weather adjusted ${p} % more than in the 7 days before.`,
    tip_sizes: "Enter the radiator sizes in the settings for a better split.",
    meter: "Meter reading",
    meter_last: (v, d) => `Last ${v} on ${d}`,
    meter_none: "No reading yet",
    meter_save: "Save",
    meter_saved: "Saved",
    meter_low: "Lower than the last reading",
    meter_bad: "Please enter a number",
    meter_photo_failed: "Reading saved, the photo was not. Add it again under \"All meter readings\".",
    photo_failed: "The photo was not saved.",
    photo_big: "The photo is larger than 15 MB.",
    photo: "Photo",
    photo_add: "Add photo",
    photo_show: (n) => `Show photo ${n}`,
    photo_close: "Close photo",
    photo_save: "Save photo",
    photo_added: (d) => `photo added ${d}`,
    rough: "Rough estimate. It gets accurate with two meter readings, a few days of heating apart.",
    loading: "Loading …",
    ed_view: "Start view",
    ed_usage: "Show tabs",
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
  .tabs, .periods { display: flex; gap: 4px; padding: 3px; margin: 8px 0 10px; border-radius: 999px; background: var(--secondary-background-color, rgba(127,127,127,.1)); }
  .tabs button, .periods button { all: unset; flex: 1; text-align: center; padding: 5px 8px; border-radius: 999px; cursor: pointer;
          font-size: .875rem; color: var(--secondary-text-color); }
  .tabs button.on, .periods button.on { background: var(--card-background-color, #fff); color: var(--primary-text-color); font-weight: 500;
          box-shadow: 0 1px 2px rgba(0,0,0,.2); }
  .tabs button:focus-visible, .periods button:focus-visible { outline: 2px solid var(--primary-color); }
  :host([dark]) .tabs button.on, :host([dark]) .periods button.on { background: color-mix(in srgb, var(--primary-text-color) 18%, transparent); }
  .u-big { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 14px; color: var(--primary-text-color); font-variant-numeric: tabular-nums; }
  .u-big b { font-size: 2rem; font-weight: 600; line-height: 1.2; }
  .u-big span { font-size: 1.25rem; }
  .u-sub { font-size: .8125rem; color: var(--secondary-text-color); margin-top: 2px; }
  .u h3 { margin: 16px 0 8px; font-size: .875rem; font-weight: 600; color: var(--primary-text-color); }
  .u-chart { display: flex; align-items: flex-end; gap: 3px; height: 64px; }
  .u-chart b { flex: 1 1 0; border-radius: 3px 3px 0 0; background: var(--hc-heat); min-height: 2px; }
  .u-chart b.none { background: var(--hc-track); }
  .u-chart b:hover { outline: 2px solid var(--primary-text-color); outline-offset: 1px; }
  .u-room { display: grid; grid-template-columns: 1fr auto; gap: 4px 12px; margin-bottom: 8px; font-size: .875rem; color: var(--primary-text-color); }
  .u-room span:nth-child(2) { font-variant-numeric: tabular-nums; }
  .u-room .bar { grid-column: 1 / -1; margin: 0; }
  .u ul { margin: 0; padding-left: 18px; font-size: .875rem; color: var(--primary-text-color); }
  .u-meter { display: flex; gap: 8px; margin-top: 8px; }
  .u-meter input { flex: 1; min-width: 0; padding: 8px 10px; border-radius: 8px; border: 1px solid var(--hc-track); font: inherit;
          background: transparent; color: var(--primary-text-color); }
  .u-table { display: grid; grid-template-columns: 1fr auto; row-gap: 4px; margin: 12px 0 10px; font-size: .875rem; color: var(--primary-text-color); font-variant-numeric: tabular-nums; }
  .u-table span:nth-child(even) { text-align: right; padding-left: 12px; }
  .u-table .sum { border-top: 1px solid var(--hc-track); padding-top: 4px; font-weight: 600; }
  .u-link { all: unset; cursor: pointer; display: inline-block; margin-top: 14px; font-size: .875rem; color: var(--primary-color); }
  .u-link + .u-link { margin-left: 16px; }
  .u-link:focus-visible { outline: 2px solid var(--primary-color); }
  .u-log { max-height: 260px; overflow-y: auto; margin-top: 8px; font-size: .8125rem; color: var(--primary-text-color); font-variant-numeric: tabular-nums; }
  .u-log div { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0 12px; padding: 4px 0; border-top: 1px solid var(--hc-track); }
  .u-log small { width: 100%; color: var(--secondary-text-color); }
  .u-log .gone b { text-decoration: line-through; }
  .u-meter .u-photo { padding: 8px 12px; background: transparent; color: var(--primary-text-color); border: 1px solid var(--hc-track); --mdc-icon-size: 20px; white-space: nowrap; }
  .u-meter .u-photo.on { border-color: var(--hc-heat); color: var(--hc-heat); }
  .u-log .u-link { margin: 2px 12px 0 0; font-size: .8125rem; }
  .u-view { margin-top: 8px; }
  .u-view img { display: block; max-width: 100%; max-height: 420px; border-radius: 8px; }
  .u-view a { display: inline-block; margin-top: 14px; margin-right: 16px; font-size: .875rem; color: var(--primary-color); }
  .u-meter button { padding: 8px 16px; border: 0; border-radius: 8px; font: inherit; cursor: pointer; background: var(--hc-heat); color: #fff; }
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
      this._usageAt = 0;
      this._loadHistory();
    };
    this._sig = "";
    this._view = null; // "now" or "usage", chosen by a tab
    this._period = "week";
    this._usage = null;
    this._usageAt = 0;
    this._usageBusy = false;
    this._inputs = {}; // typed meter readings (heat, warm, cold), kept across renders
    this._notes = {};
    this._log = null; // all readings, loaded while the list is open
    this._photos = {}; // chosen for the next reading, per meter
    this._view_photo = null; // the stored photo that is open
    this._logNote = null;
    this.attachShadow({ mode: "open" });
  }

  // ------------------------------------------------------------------ HA card API
  setConfig(config) {
    this._config = { show_timeline: true, hours: 24, sort: "default", design: "auto", view: "now", show_usage: true, ...config };
    this._view = null;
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
    const sig = JSON.stringify([data?.state, data?.rooms, data?.design, data?.features, this._lang()]);
    if (sig !== this._sig) {
      this._sig = sig;
      this._render();
    }
    if (data && this._shown() !== "now" && Date.now() - this._usageAt > 60 * 1000) this._loadUsage();
    if (!data) this._histAt = 0; // integration is (re)starting: load again as soon as it is back
    else if (Date.now() - this._histAt > 5 * 60 * 1000) this._loadHistory();
  }

  // ------------------------------------------------------------------ data
  /** Chosen in the settings of the integration, otherwise the language of Home Assistant. */
  _lang() {
    if (this._langSetting === "de" || this._langSetting === "en") return this._langSetting;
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
    this._langSetting = st.attributes.language; // stays while the integration reloads, so the text does not flicker
    let rooms = (st.attributes.rooms || []).slice();
    if (this._config.sort === "valve") rooms.sort((a, b) => (b.pct ?? -1) - (a.pct ?? -1));
    if (this._config.sort === "name") rooms.sort((a, b) => a.name.localeCompare(b.name, this._lang()));
    return { state: st.state, rooms, total: st.attributes.total_rooms ?? rooms.length, design: st.attributes.card_design, features: st.attributes.features || [] };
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

  // ------------------------------------------------------------------ consumption
  /** Water and Year only show up when they are set up in the integration. */
  _views() {
    if (this._config?.show_usage === false) return ["now"];
    const features = this._data()?.features || [];
    return ["now", "usage", ...["water", "year"].filter((f) => features.includes(f))];
  }

  _shown() {
    const view = this._view || this._config?.view;
    return this._views().includes(view) ? view : "now";
  }

  async _loadUsage() {
    if (this._usageBusy || !this._hass?.callWS) return;
    this._usageBusy = true;
    this._usageAt = Date.now();
    try {
      this._usage = await this._hass.callWS({ type: "valve_watch/usage" });
    } catch (err) {
      // Valve Watch is starting or restarting: keep what is shown, try again with the next update
      this._usageAt = Date.now() - 55 * 1000;
    } finally {
      this._usageBusy = false;
    }
    if (this._shown() !== "now") this._render();
  }

  _kwh(value) {
    return `${this._num(value, value < 10 ? 1 : 0)} kWh`;
  }

  _eur(value) {
    return new Intl.NumberFormat(this._lang(), { style: "currency", currency: "EUR" }).format(value);
  }

  _signed(value) {
    return (value > 0 ? "+" : value < 0 ? "−" : "±") + Math.abs(value);
  }

  _usageBody() {
    const t = this._t();
    const u = this._usage;
    if (!u) return `<div class="empty">${esc(t.loading)}</div>`;
    const p = u.periods[this._period];
    const names = Object.fromEntries(u.rooms.map((r) => [r.key, r.name]));
    const approx = u.calibrated ? "" : "≈ ";

    const compare = [];
    if (this._period === "day" && p.previous_kwh !== null) compare.push(t.yesterday(this._kwh(p.previous_kwh)));
    if (p.change !== null) compare.push((this._period === "week" ? t.vs_week : t.vs_month)(this._signed(p.change)));
    if (p.change_weather !== null) compare.push(t.weather_adj(this._signed(p.change_weather)));

    const periods = ["day", "week", "month"]
      .map((k) => `<button data-period="${k}" class="${k === this._period ? "on" : ""}" aria-pressed="${k === this._period}">${esc(t["period_" + k])}</button>`)
      .join("");

    const max = Math.max(0.1, ...u.chart.map((d) => d.kwh || 0));
    const chart = u.chart
      .map((d) => {
        const day = new Date(d.date + "T12:00:00").toLocaleDateString(this._lang(), { weekday: "short", day: "numeric", month: "numeric" });
        const tip = `${day} · ${d.kwh === null ? t.tip_nodata : this._kwh(d.kwh)}${d.temp === null ? "" : " · " + t.outdoor(this._num(d.temp))}`;
        return `<b class="${d.kwh === null ? "none" : ""}" style="height:${Math.round(((d.kwh || 0) / max) * 100)}%" data-tip="${esc(tip)}"></b>`;
      })
      .join("");

    const ranked = Object.entries(p.rooms).sort((a, b) => b[1].kwh - a[1].kwh);
    const top = Math.max(0.001, ranked[0]?.[1].kwh || 0);
    const rooms = ranked
      .map(([key, v]) => {
        const share = p.kwh > 0 ? Math.round((v.kwh / p.kwh) * 100) : 0;
        const money = v.cost === null ? "" : ` · ${this._eur(v.cost)}`;
        return `<div class="u-room"><span>${esc(names[key])}</span><span>${esc(`${this._kwh(v.kwh)}${money} · ${share} %`)}</span>
          <div class="bar"><i style="width:${Math.round((v.kwh / top) * 100)}%"></i></div></div>`;
      })
      .join("");

    const tips = u.tips.map((tip) => {
      if (tip.code === "hidden") return t.tip_room_hidden(names[tip.room], tip.percent);
      if (tip.code === "top") return t.tip_room_top(names[tip.room], tip.percent);
      return t.tip_more(tip.percent);
    });
    if (u.rooms.some((r) => !r.sized)) tips.push(t.tip_sizes);

    const last = u.reading
      ? t.meter_last(`${this._num(u.reading.kwh, 3)} kWh`, new Date(u.reading.ts).toLocaleDateString(this._lang()))
      : t.meter_none;

    return `<div class="u">
      <div class="periods">${periods}</div>
      <div class="u-big"><b>${esc(approx + this._kwh(p.kwh))}</b>${p.cost === null ? "" : `<span>${esc(approx + this._eur(p.cost))}</span>`}</div>
      ${compare.length ? `<div class="u-sub u-compare">${esc(compare.join(" · "))}</div>` : ""}
      <div class="u-sub">${esc(t.heated(this._dur(p.heat_min)))}</div>
      ${this._period === "month" && u.fixed_per_year && u.price !== null ? `<div class="u-sub">${esc(t.fixed(this._eur(u.fixed_per_year / 12)))}</div>` : ""}
      <h3>${esc(t.chart_title)}</h3><div class="u-chart">${chart}</div>
      <h3>${esc(t.by_room)}</h3>${rooms}
      ${tips.length ? `<h3>${esc(t.tips)}</h3><ul class="u-tips">${tips.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      <h3>${esc(t.meter)}</h3>
      <div class="u-sub">${esc(last)}</div>
      ${this._meterField("heat", "kWh", t.meter)}
      ${u.calibrated ? "" : `<div class="u-sub">${esc(t.rough)}</div>`}
      ${this._logBlock()}
    </div>`;
  }

  _meterField(key, unit, label) {
    const t = this._t();
    const note = this._notes[key];
    const chosen = !!this._photos[key];
    return `<div class="u-meter" data-meter="${key}"><input type="text" inputmode="decimal" aria-label="${esc(label)} (${unit})" placeholder="${unit}" value="${esc(this._inputs[key] || "")}"><button class="u-photo ${chosen ? "on" : ""}" aria-label="${esc(t.photo_add)}" aria-pressed="${chosen}" title="${esc(t.photo_add)}"><ha-icon icon="${chosen ? "mdi:camera-check" : "mdi:camera-outline"}"></ha-icon></button><button class="u-save">${esc(t.meter_save)}</button></div>
      <div class="u-sub u-note">${esc(note ? t[note] : "")}</div>`;
  }

  /** When a reading was taken; the one from the bill has a date only. */
  _when(iso) {
    if (iso.length === 10) return [this._date(iso), ""];
    return [this._date(iso), new Date(iso).toLocaleTimeString(this._lang(), { hour: "2-digit", minute: "2-digit" })];
  }

  _logRow(row) {
    const t = this._t();
    return {
      meter: t["w_" + row.meter],
      when: this._when(row.ts),
      value: Number(row.value).toLocaleString(this._lang(), { maximumFractionDigits: 3 }),
      unit: row.meter === "heat" ? "kWh" : "m³",
      source: row.source ? t["log_" + row.source] : "",
      deleted: row.deleted ? this._when(row.deleted).join(" ") : "",
      photos: row.photos || [],
    };
  }

  _logBlock() {
    const t = this._t();
    if (!this._log) return `<button class="u-link u-log-toggle">${esc(t.log_show)}</button>`;
    const rows = this._log
      .map((row) => {
        const r = this._logRow(row);
        // a photo from a later day says so, it shows the meter as it was then
        const late = r.photos.filter((p) => p.added.slice(0, 10) !== row.ts.slice(0, 10)).map((p) => t.photo_added(this._date(p.added)));
        const info = [r.when.join(" ").trim(), r.source, r.deleted && t.log_deleted(r.deleted), ...late].filter(Boolean).join(" · ");
        const links = r.photos.map((p, i) => `<button class="u-link u-photo-show" data-file="${esc(p.file)}">${esc(t.photo_show(r.photos.length > 1 ? i + 1 : "").replace("  ", " "))}</button>`);
        if (row.source !== "bill" && !row.deleted && r.photos.length < 5)
          links.push(`<button class="u-link u-photo-add" data-meter="${esc(row.meter)}" data-ts="${esc(row.ts)}">${esc(t.photo_add)}</button>`);
        return `<div class="${r.deleted ? "gone" : ""}"><span>${esc(r.meter)}</span><b>${esc(`${r.value} ${r.unit}`)}</b><small>${esc(info)}</small>${links.length ? `<small>${links.join("")}</small>` : ""}</div>`;
      })
      .join("");
    return `<button class="u-link u-log-toggle">${esc(t.log_hide)}</button>${this._log.length ? `<button class="u-link u-log-csv">${esc(t.log_csv)}</button>` : ""}
      <div class="u-log">${rows || esc(t.log_empty)}</div>
      ${this._logNote ? `<div class="u-sub">${esc(t[this._logNote])}</div>` : ""}${this._photoView()}`;
  }

  // ------------------------------------------------------------------ photos of the meter
  _photoView() {
    const t = this._t();
    const shown = this._view_photo;
    if (!shown) return "";
    // browsers cannot show HEIC, it can only be saved
    const image = shown.file.endsWith(".heic") ? "" : `<img src="${esc(shown.url)}" alt="${esc(t.photo)}">`;
    return `<div class="u-view">${image}<a href="${esc(shown.url)}" download="${esc(shown.file)}">${esc(t.photo_save)}</a><button class="u-link u-photo-close">${esc(t.photo_close)}</button></div>`;
  }

  /** The file picker stays outside of the shadow root, so that a redraw cannot remove it while it is open. */
  _pickPhoto(done) {
    if (!this._picker) {
      this._picker = document.createElement("input");
      this._picker.type = "file";
      this._picker.accept = "image/*";
      this._picker.style.display = "none";
      this.appendChild(this._picker);
    }
    this._picker.value = "";
    this._picker.onchange = () => this._picker.files[0] && done(this._picker.files[0]);
    this._picker.click();
  }

  /** Returns "" or the text key that says what went wrong. */
  async _sendPhoto(meter, ts, file) {
    if (file.size > 15 * 1024 * 1024) return "photo_big";
    try {
      const res = await this._hass.fetchWithAuth(`/api/valve_watch/photos?meter=${meter}&ts=${encodeURIComponent(ts)}`, { method: "POST", body: file });
      return res.ok ? "" : "photo_failed";
    } catch (err) {
      return "photo_failed";
    }
  }

  async _showPhoto(file) {
    this._closePhoto();
    try {
      const res = await this._hass.fetchWithAuth(`/api/valve_watch/photos/${encodeURIComponent(file)}`);
      if (!res.ok) throw new Error(res.status);
      this._view_photo = { file, url: URL.createObjectURL(await res.blob()) };
      this._logNote = null;
    } catch (err) {
      this._logNote = "photo_failed";
    }
    this._render();
  }

  _closePhoto() {
    if (this._view_photo) URL.revokeObjectURL(this._view_photo.url);
    this._view_photo = null;
  }

  /** Semicolons and the decimal sign of the language, so that a spreadsheet opens it as it is. */
  _csv() {
    const quote = (v) => `"${String(v).replace(/"/g, '""')}"`;
    const rows = this._log.map((row) => {
      const r = this._logRow(row);
      const value = String(row.value);
      const files = r.photos.map((p) => p.file).join(", ");
      return [r.meter, r.when[0], r.when[1], this._lang() === "de" ? value.replace(".", ",") : value, r.unit, r.source, r.deleted, files];
    });
    return [this._t().log_head, ...rows].map((cells) => cells.map(quote).join(";")).join("\r\n");
  }

  _download() {
    const link = document.createElement("a");
    // the mark at the start tells Excel that the text is UTF-8
    link.href = URL.createObjectURL(new Blob(["\ufeff" + this._csv()], { type: "text/csv;charset=utf-8" }));
    link.download = `valve-watch-${new Date().toISOString().slice(0, 10)}.csv`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }

  async _loadLog() {
    try {
      this._log = (await this._hass.callWS({ type: "valve_watch/readings" })).readings;
    } catch (err) {
      return; // Home Assistant is restarting, the button stays
    }
    this._render();
  }

  _date(iso) {
    // noon, so that a plain date does not slip to the day before
    return new Date(iso.length === 10 ? `${iso}T12:00:00` : iso).toLocaleDateString(this._lang());
  }

  _m3(value) {
    return `${this._num(value, value < 10 ? 2 : 1)} m³`;
  }

  _waterBody() {
    const t = this._t();
    const water = this._usage?.water;
    if (!water) return `<div class="empty">${esc(t.loading)}</div>`;
    const meters = ["warm", "cold"].map((key) => [key, water.meters[key]]);
    const known = meters.filter(([, m]) => m.amount !== null);
    const amount = known.reduce((sum, [, m]) => sum + m.amount, 0);
    const cost = known.length && known.every(([, m]) => m.cost !== null) ? known.reduce((sum, [, m]) => sum + m.cost, 0) : null;
    const head = known.length
      ? `<div class="u-big"><b>${esc(this._m3(amount))}</b>${cost === null ? "" : `<span>${esc(this._eur(cost))}</span>`}</div>
         <div class="u-sub">${esc(t.water_total)}</div>`
      : `<div class="u-sub">${esc(t.water_need)}</div>`;
    const parts = meters
      .map(([key, m]) => {
        const lines = [];
        if (m.amount !== null) {
          const money = m.cost === null ? "" : ` · ${this._eur(m.cost)}`;
          lines.push(`${this._m3(m.amount)}${money} ${t.since_date(this._date(m.since))} · ${t.per_day(this._num(m.litres_per_day, 0))}`);
        }
        if (m.per_year !== null) {
          const money = m.cost_per_year === null ? "" : ` · ${this._eur(m.cost_per_year)}`;
          lines.push(t.per_year(`${this._m3(m.per_year)}${money}`));
        }
        lines.push(m.reading ? t.meter_last(`${this._num(m.reading.m3, 3)} m³`, this._date(m.reading.ts)) : t.meter_none);
        return `<h3>${esc(t["w_" + key])}</h3>${lines.map((x) => `<div class="u-sub">${esc(x)}</div>`).join("")}${this._meterField(key, "m³", t["w_" + key])}`;
      })
      .join("");
    const fixed = water.fixed_per_year ? `<div class="u-sub">${esc(t.water_fixed(this._eur(water.fixed_per_year)))}</div>` : "";
    return `<div class="u">${head}${fixed}${parts}${this._logBlock()}</div>`;
  }

  _yearBody() {
    const t = this._t();
    const y = this._usage?.year;
    if (!y) return `<div class="empty">${esc(t.loading)}</div>`;
    const round = (v) => new Intl.NumberFormat(this._lang(), { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(v);
    const head =
      y.balance === null
        ? `<div class="u-sub">${esc(t.year_open(y.year))}</div>`
        : `<div class="u-sub">${esc((y.balance > 0 ? t.year_pay : t.year_credit)(y.year))}</div>
           <div class="u-big"><b>≈ ${esc(round(Math.abs(y.balance)))}</b></div>`;
    const rows = Object.entries(y.parts).map(([key, part]) => [t["w_" + key], part ? round(part.cost) : "–"]);
    rows.push([t.w_other, round(y.other)]);
    if (y.total !== null) rows.push([t.year_total, round(y.total), "sum"]);
    rows.push([t.year_advances, round(y.advances)]);
    const table = rows.map(([k, v, c = ""]) => `<span class="${c}">${esc(k)}</span><span class="${c}">${esc(v)}</span>`).join("");
    const basis = Object.entries(y.parts)
      .filter(([, part]) => part)
      .map(([key, part]) => `${t["w_" + key]} ${this._date(part.from)} – ${this._date(part.to)}`);
    const notes = [];
    if (y.total !== null) notes.push(t.year_needed(round(y.monthly_needed)));
    if (y.missing.length) notes.push(t.year_missing(y.missing.map((key) => t["w_" + key]).join(", ")));
    if (basis.length) notes.push(t.year_basis(basis.join(", ")));
    notes.push(t.year_note);
    return `<div class="u">${head}<div class="u-table">${table}</div>${notes.map((x) => `<div class="u-sub">${esc(x)}</div>`).join("")}</div>`;
  }

  /** "12345", "12.345,5" and "12,345.5" are all fine. */
  static parseReading(text) {
    let s = String(text).replace(/[\s]|kwh|m³|m3/gi, "");
    if (s.includes(",") && s.lastIndexOf(",") > s.lastIndexOf(".")) s = s.replace(/\./g, "").replace(",", ".");
    else s = s.replace(/,/g, "");
    return /^\d+(\.\d+)?$/.test(s) ? Number(s) : null;
  }

  async _saveReading(key) {
    const u = this._usage;
    const source = key === "heat" ? u : u.water.meters[key];
    const last = key === "heat" ? source.reading?.kwh : source.reading?.m3;
    const value = ValveWatchCard.parseReading(this._inputs[key] || "");
    if (value === null) this._notes[key] = "meter_bad";
    else if (last !== undefined && value < last) this._notes[key] = "meter_low";
    else {
      await this._hass.callService("number", "set_value", { entity_id: source.reading_entity, value });
      this._inputs[key] = "";
      this._notes[key] = "meter_saved";
      const photo = this._photos[key];
      if (photo) {
        delete this._photos[key];
        const rows = (await this._hass.callWS({ type: "valve_watch/readings" })).readings;
        const row = rows.find((r) => r.meter === key && r.source === "manual" && !r.deleted && r.value === value);
        if (!row || (await this._sendPhoto(key, row.ts, photo))) this._notes[key] = "meter_photo_failed";
      }
      this._usageAt = 0;
      await this._loadUsage();
      if (this._log) await this._loadLog();
    }
    this._render();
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
    const view = data ? this._shown() : "now";
    const usage = view !== "now";
    // do not rebuild the card under the cursor while the meter reading is typed
    if (usage && this.shadowRoot.activeElement?.tagName === "INPUT") return;
    const tabs =
      this._config.show_usage === false
        ? ""
        : `<div class="tabs">${this._views()
            .map((v) => `<button data-view="${v}" class="${v === this._shown() ? "on" : ""}" aria-pressed="${v === this._shown()}">${esc(t["tab_" + v])}</button>`)
            .join("")}</div>`;
    let body;
    if (!data) {
      body = `<div class="empty">${esc(t.no_entity)}</div>`;
    } else if (usage) {
      const title = `<div class="top"><h2>${esc(this._config.title || t.title)}</h2></div>`;
      const content = view === "water" ? this._waterBody() : view === "year" ? this._yearBody() : this._usageBody();
      body = `${modern ? `<div class="vc">${title}</div>` : title}${tabs}${content}`;
    } else if (modern) {
      body = this._modernBody(data, tabs);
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
      body = `<div class="top"><h2>${esc(this._config.title || t.title)}</h2><div class="chips">${chips}</div></div>${tabs}${hint}${data.rooms
        .map((r) => this._room(r))
        .join("")}`;
    }
    const scrolled = this.shadowRoot.querySelector(".u-log")?.scrollTop || 0;
    this.shadowRoot.innerHTML = `<style>${STYLE}${modern ? MODERN_STYLE : ""}</style><ha-card>${body}</ha-card><div class="tip"></div>`;
    const log = this.shadowRoot.querySelector(".u-log");
    if (log) log.scrollTop = scrolled;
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
  _modernBody(data, tabs = "") {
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
      <span class="pill ${state}">${esc(text)}</span></div>${tabs}${hint}<div class="rooms">${data.rooms.map((r) => this._tile(r)).join("")}</div></div>`;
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
    root.querySelectorAll(".tabs button").forEach((btn) =>
      btn.addEventListener("click", () => {
        this._view = btn.dataset.view;
        this._notes = {};
        this._render();
        if (this._view !== "now") this._loadUsage();
      })
    );
    root.querySelectorAll(".periods button").forEach((btn) =>
      btn.addEventListener("click", () => {
        this._period = btn.dataset.period;
        this._render();
      })
    );
    root.querySelectorAll(".u-meter").forEach((field) => {
      const key = field.dataset.meter;
      const input = field.querySelector("input");
      input.addEventListener("input", () => (this._inputs[key] = input.value));
      input.addEventListener("keydown", (ev) => {
        if (ev.key !== "Enter") return;
        input.blur();
        this._saveReading(key);
      });
      field.querySelector(".u-photo").addEventListener("click", () => {
        if (this._photos[key]) {
          delete this._photos[key]; // a second tap takes the photo back
          return this._render();
        }
        this._pickPhoto((file) => {
          this._photos[key] = file;
          root.activeElement?.blur?.();
          this._render();
        });
      });
      field.querySelector(".u-save").addEventListener("click", () => {
        root.activeElement?.blur?.();
        this._saveReading(key);
      });
    });
    root.querySelector(".u-log-toggle")?.addEventListener("click", () => {
      if (!this._log) return this._loadLog();
      this._log = null;
      this._logNote = null;
      this._closePhoto();
      this._render();
    });
    root.querySelectorAll(".u-photo-add").forEach((btn) =>
      btn.addEventListener("click", () => {
        const { meter, ts } = btn.dataset;
        this._pickPhoto(async (file) => {
          this._logNote = (await this._sendPhoto(meter, ts, file)) || null;
          await this._loadLog();
        });
      })
    );
    root.querySelectorAll(".u-photo-show").forEach((btn) => btn.addEventListener("click", () => this._showPhoto(btn.dataset.file)));
    root.querySelector(".u-photo-close")?.addEventListener("click", () => {
      this._closePhoto();
      this._render();
    });
    root.querySelector(".u-log-csv")?.addEventListener("click", () => this._download());
    const tip = root.querySelector(".tip");
    root.querySelectorAll(".strip b, .u-chart b").forEach((bar) => {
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
    this._form.data = { show_timeline: true, hours: 24, sort: "default", design: "auto", view: "now", show_usage: true, ...this._config };
    this._form.schema = [
      { name: "title", selector: { text: {} } },
      { name: "entity", selector: { entity: { domain: "sensor" } } },
      { name: "show_usage", selector: { boolean: {} } },
      {
        name: "view",
        selector: {
          select: {
            mode: "dropdown",
            options: [
              { value: "now", label: t.tab_now },
              { value: "usage", label: t.tab_usage },
              { value: "water", label: t.tab_water },
              { value: "year", label: t.tab_year },
            ],
          },
        },
      },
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
    const labels = { view: t.ed_view, show_usage: t.ed_usage, design: t.ed_design, title: t.ed_title, entity: t.ed_entity, show_timeline: t.ed_timeline, hours: t.ed_hours, sort: t.ed_sort };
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
