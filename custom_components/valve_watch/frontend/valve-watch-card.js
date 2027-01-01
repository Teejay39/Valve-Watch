/*
 * Valve Watch card - shows how much each radiator really heats.
 * Plain web component, no dependencies. Part of the Valve Watch integration.
 */

/* Comes from the address the card was loaded from (?v=<version>-<hash>), so it cannot get out of sync.
 * The fallback is for other addresses and must match VERSION in const.py (a test checks that). */
const FALLBACK_VERSION = "0.7.3";
const VERSION = /[?&]v=(\d+\.\d+\.\d+)-/.exec(import.meta.url)?.[1] ?? FALLBACK_VERSION;

/* ---------------------------------------------------------------- notice after an update
 * An open page (e.g. a wall tablet) keeps the old card. After every (re)connect the card asks for the
 * version of the integration. If that is newer, every card shows a notice. Only its button reloads the page. */
const liveCards = new Set(); // cards that are on the page right now
let updateReady = false;
let watchedConnection = null;
let versionTimer = null;

function isNewer(a, b) {
  const [x, y] = [a, b].map((v) => String(v || "").split(".").map((n) => parseInt(n, 10) || 0));
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0);
  }
  return false;
}

/** While Home Assistant is still starting it does not know the command yet: ask again a bit later. */
async function checkVersion(connection, tries = 60) {
  clearTimeout(versionTimer);
  try {
    const { version } = await connection.sendMessagePromise({ type: "valve_watch/version" });
    if (isNewer(version, VERSION)) {
      updateReady = true;
      liveCards.forEach((card) => card.showUpdate());
    }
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

/** The bar at the top of a card, hidden until there is a new version. */
function updateBar() {
  const text = document.createElement("span");
  const button = document.createElement("button");
  button.type = "button";
  button.addEventListener("click", () => location.reload());
  const bar = document.createElement("div");
  bar.className = "upd";
  bar.setAttribute("role", "status");
  bar.hidden = true;
  bar.append(text, button);
  bar.label = (t) => {
    if (!updateReady) return;
    text.textContent = t.update_available;
    button.textContent = t.update_reload;
    bar.hidden = false;
  };
  return bar;
}

const TEXT = {
  de: {
    title: "Valve Watch",
    update_available: "Neue Version verfügbar",
    update_reload: "Neu laden",
    heating_of: (n, t) => `${n} von ${t} heizen`,
    warn_n: (n) => `${n} ${n === 1 ? "Warnung" : "Warnungen"}`,
    all_quiet: "Alles ruhig",
    heating_n: (n) => `${n} ${n === 1 ? "heizt" : "heizen"}`,
    action_heating: "heizt",
    action_idle: "Leerlauf",
    action_off: "aus",
    action_unknown: "unbekannt",
    thermostat_says: "Thermostat",
    valve_open: (p) => `Ventil ${p} % offen`,
    valve_real: "Ventil tatsächlich",
    angles: "Winkel",
    angle_values: (o, c) => `öffnen ${o} % · schließen ${c} %`,
    source_heating: (o) => `Öffnungswinkel (${o} %)`,
    source_idle: (c) => `100 − Schließwinkel (${c} %)`,
    source_off: "Thermostat ist aus",
    source_unknown: "Zustand unklar, größerer Wert",
    meters: "Zählerstände",
    meters_close: "Schließen",
    meters_hint: "Alle Zähler an einer Stelle. Leere Felder bleiben unverändert.",
    meters_save: "Speichern",
    meter_need: "Bitte auch den Stand eintragen",
    sort_label: "Sortierung",
    sort_room: "Nach Räumen",
    sort_manual: "Selbst sortiert",
    sort_setup: "Wie eingerichtet",
    sort_valve: "Ventil offen",
    sort_name: "Name",
    reorder: "Reihenfolge ändern",
    done: "Fertig",
    drag_hint: "Zum Verschieben am Griff ziehen",
    drag: (n) => `${n} verschieben, Pfeiltasten hoch und runter`,
    sort_failed: "Die Sortierung wurde nicht gespeichert.",
    target: (v) => `Soll ${v}°`,
    offline: "nicht erreichbar",
    tips_n: (n) => `${n} ${n === 1 ? "Tipp" : "Tipps"}`,
    more_info: "Mehr dazu",
    year_projection: "Aufs Jahr gerechnet",
    year_how: "So wird gerechnet",
    heat_time: "Heizdauer",
    today: "heute",
    week: "Woche",
    month: "Monat",
    hidden_today: "Im Leerlauf heute",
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
    ed_timeline: "Verlauf in den Details",
    ed_sort: "Sortierung",
    ed_sort_default: "in der Karte gewählt",
    ed_sort_valve: "nach Ventilöffnung",
    ed_sort_name: "nach Name",
    ed_sort_room: "nach Räumen",
    ed_sort_manual: "selbst sortiert",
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
    tip_room_top: (r, p) => `${r} braucht ${p} % der Wärme.`,
    tip_more: (p) => `Auch wetterbereinigt ${p} % mehr als in den 7 Tagen davor.`,
    tip_sizes: "Für eine bessere Verteilung die Heizkörpergrößen in den Einstellungen eintragen.",
    meter: "Zählerstand",
    meter_last: (v, d) => `Zuletzt ${v} am ${d}`,
    meter_none: "Noch kein Zählerstand",
    meter_saved: "Gespeichert",
    meter_low: "Kleiner als der letzte Stand",
    meter_bad: "Bitte eine Zahl eingeben",
    meter_failed: "Nicht gespeichert",
    doubt: (v) => `Das wären ${v} mehr als beim letzten Stand. Fehlt das Komma?`,
    doubt_use: (v) => `${v} speichern`,
    doubt_keep: (v) => `${v} stimmt, speichern`,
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
    update_available: "New version available",
    update_reload: "Reload",
    heating_of: (n, t) => `${n} of ${t} heating`,
    warn_n: (n) => `${n} ${n === 1 ? "warning" : "warnings"}`,
    all_quiet: "All quiet",
    heating_n: (n) => `${n} heating`,
    action_heating: "heating",
    action_idle: "idle",
    action_off: "off",
    action_unknown: "unknown",
    thermostat_says: "Thermostat",
    valve_open: (p) => `valve ${p} % open`,
    valve_real: "Valve actual",
    angles: "Degrees",
    angle_values: (o, c) => `opening ${o} % · closing ${c} %`,
    source_heating: (o) => `opening degree (${o} %)`,
    source_idle: (c) => `100 − closing degree (${c} %)`,
    source_off: "thermostat is off",
    source_unknown: "state unclear, higher value",
    meters: "Meter readings",
    meters_close: "Close",
    meters_hint: "All meters in one place. Empty fields stay as they are.",
    meters_save: "Save",
    meter_need: "Please enter the reading too",
    sort_label: "Sorting",
    sort_room: "By room",
    sort_manual: "My order",
    sort_setup: "As set up",
    sort_valve: "Valve opening",
    sort_name: "Name",
    reorder: "Change order",
    done: "Done",
    drag_hint: "Drag the handle to move",
    drag: (n) => `Move ${n}, arrow keys up and down`,
    sort_failed: "The sorting was not saved.",
    target: (v) => `target ${v}°`,
    offline: "unreachable",
    tips_n: (n) => `${n} ${n === 1 ? "hint" : "hints"}`,
    more_info: "More",
    year_projection: "Projected over a year",
    year_how: "How this is worked out",
    heat_time: "Heating time",
    today: "today",
    week: "week",
    month: "month",
    hidden_today: "While idle today",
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
    ed_timeline: "History in the details",
    ed_sort: "Sorting",
    ed_sort_default: "as chosen in the card",
    ed_sort_valve: "by valve opening",
    ed_sort_name: "by name",
    ed_sort_room: "by room",
    ed_sort_manual: "my order",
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
    tip_room_top: (r, p) => `${r} takes ${p} % of the heat.`,
    tip_more: (p) => `Even weather adjusted ${p} % more than in the 7 days before.`,
    tip_sizes: "Enter the radiator sizes in the settings for a better split.",
    meter: "Meter reading",
    meter_last: (v, d) => `Last ${v} on ${d}`,
    meter_none: "No reading yet",
    meter_saved: "Saved",
    meter_low: "Lower than the last reading",
    meter_bad: "Please enter a number",
    meter_failed: "Not saved",
    doubt: (v) => `That would be ${v} more than the last reading. Is the decimal point missing?`,
    doubt_use: (v) => `Save ${v}`,
    doubt_keep: (v) => `${v} is right, save`,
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
   
    --hc-warn: var(--warning-color, #ffa600);
    --hc-track: var(--divider-color, rgba(127,127,127,.25));
    display: block;
  }
  :host([dark]) { --hc-heat: #e76624; }
  ha-card { padding: 16px; overflow: visible; }
  .upd { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px 10px; padding: 8px 10px; margin-bottom: 10px;
         border-radius: 8px; font-size: .875rem; color: var(--primary-text-color); background: color-mix(in srgb, var(--primary-color) 18%, transparent); }
  .upd[hidden] { display: none; }
  .upd button { font: inherit; font-weight: 500; border: none; border-radius: 16px; min-height: 32px; padding: 4px 14px; cursor: pointer;
                background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .top { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; margin-bottom: 4px; }
  .top > div { min-width: 0; }
  h2 { margin: 0; font-size: 1.25rem; font-weight: 500; color: var(--primary-text-color); }
  .meta { display: block; margin-top: 2px; font-size: .875rem; color: var(--secondary-text-color); }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
  .chip { display: inline-flex; align-items: center; gap: 6px; padding: 2px 10px; border-radius: 999px;
          border: 1px solid var(--hc-track); font-size: .8125rem; color: var(--primary-text-color); white-space: nowrap; }
  .chip i { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .chip.heat i { background: var(--hc-heat); }
  .chip.warn i { background: var(--hc-warn); }
  .chip.quiet i { background: var(--secondary-text-color); opacity: .5; }
  .btn { all: unset; box-sizing: border-box; flex: none; display: inline-flex; align-items: center; gap: 6px; padding: 5px 12px; min-height: 32px;
         border-radius: 999px; border: 1px solid var(--hc-track); font-size: .8125rem; color: var(--primary-text-color); cursor: pointer; white-space: nowrap; --mdc-icon-size: 18px; }
  .btn:focus-visible, .fold:focus-visible, .handle:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  .btn.due { border-color: var(--hc-heat); color: var(--hc-heat); }
  .btn.on { border-color: var(--hc-heat); background: var(--hc-heat); color: #fff; }
  .tools { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 6px; margin: 8px 0; }
  .note { font-size: .8125rem; color: var(--warning-color, #ffa600); margin: 6px 0; }
  .rooms { display: grid; grid-template-columns: minmax(0, 1fr); margin-top: 6px; }
  .gh { font-size: .75rem; color: var(--secondary-text-color); padding: 10px 12px 2px; }
  .g { min-width: 0; border-top: 1px solid var(--hc-track); }
  .room { --c: var(--success-color, #43a047); }
  .room + .room { border-top: 1px solid var(--hc-track); }
  .room.heat { --c: var(--hc-heat); }
  .room.warn { --c: var(--hc-warn); }
  .room.off { --c: var(--disabled-text-color, #9e9e9e); }
  .head { all: unset; box-sizing: border-box; width: 100%; cursor: pointer; display: grid; align-items: center; gap: 0 10px;
          grid-template-columns: 4px minmax(0, 1fr) auto 48px; padding: 9px 12px 9px 0; min-height: 56px; }
  .head:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; border-radius: 8px; }
  .st { align-self: stretch; border-radius: 0 3px 3px 0; background: var(--c); }
  .nm { min-width: 0; }
  .name { display: block; font-weight: 500; color: var(--primary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .status { display: block; font-size: .75rem; color: var(--c); margin-top: 2px; }
  .temps { text-align: right; white-space: nowrap; color: var(--primary-text-color); font-variant-numeric: tabular-nums; }
  .temps small { display: block; font-size: .6875rem; color: var(--secondary-text-color); }
  .pct { text-align: right; white-space: nowrap; color: var(--primary-text-color); font-variant-numeric: tabular-nums; }
  .warnmark { --mdc-icon-size: 16px; color: var(--hc-warn); vertical-align: -3px; margin-left: 6px; }
  .bar { display: block; height: 4px; border-radius: 2px; background: var(--hc-track); margin-top: 4px; overflow: hidden; }
  .bar i { display: block; height: 100%; border-radius: 2px; background: var(--hc-heat); min-width: 0; transition: width .4s; }
  .handle { all: unset; justify-self: end; align-self: stretch; display: flex; align-items: center; justify-content: center; width: 48px;
            cursor: grab; touch-action: none; -webkit-user-select: none; user-select: none; color: var(--secondary-text-color); }
  .edit .head { cursor: default; padding-right: 0; }
  .lift { position: relative; z-index: 1; box-shadow: 0 6px 18px rgba(0,0,0,.45); background: var(--card-background-color, #fff) !important; }
  .lift .handle { cursor: grabbing; }
  .strip { display: flex; align-items: flex-end; gap: 2px; height: 24px; margin-top: 6px; }
  .strip b { flex: 1 1 0; min-width: 0; border-radius: 2px 2px 0 0; background: var(--hc-track); height: 2px; }
  .strip b.heat { background: var(--hc-heat); }
  .strip b.nodata { opacity: .4; height: 1px; }
  .strip b:hover { outline: 2px solid var(--primary-text-color); outline-offset: 1px; }
  .axis { display: flex; justify-content: space-between; font-size: .6875rem; color: var(--secondary-text-color); margin-top: 2px; }
  .cap { font-size: .75rem; color: var(--secondary-text-color); margin-top: 10px; }
  .detail { display: none; margin: 0 8px 8px; padding: 10px 12px; border-radius: 10px; background: var(--secondary-background-color, rgba(127,127,127,.08)); }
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
  @media (prefers-reduced-motion: reduce) { .bar i { transition: none; } }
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
  .box { margin-top: 8px; padding: 12px; border-radius: 12px; border: 1px solid var(--hc-track); }
  .u .box h3 { margin: 0 0 8px; }
  .box .u-table { margin: 0; }
  .box > .u-chart { margin-top: 10px; }
  .row { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 0 8px; }
  .fold { all: unset; box-sizing: border-box; width: 100%; display: flex; justify-content: space-between; align-items: center; cursor: pointer;
          font-size: .875rem; color: var(--primary-text-color); --mdc-icon-size: 20px; }
  .fold + * { margin-top: 8px; }
  .meters .row { margin: 0; font-size: .875rem; color: var(--primary-text-color); }
  .u-save { all: unset; box-sizing: border-box; display: block; width: 100%; text-align: center; margin-top: 8px; padding: 10px; border-radius: 999px;
          cursor: pointer; background: var(--hc-heat); color: #fff; font-weight: 500; }
  .u-doubt .btn { margin: 0 8px 4px 0; }
  .u-save:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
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
  .u-meter .u-photo { border-radius: 8px; cursor: pointer; padding: 8px 12px; background: transparent; color: var(--primary-text-color); border: 1px solid var(--hc-track); --mdc-icon-size: 20px; white-space: nowrap; }
  .u-meter .u-photo.on { border-color: var(--hc-heat); color: var(--hc-heat); }
  .u-log .u-link { margin: 2px 12px 0 0; font-size: .8125rem; }
  .u-view { margin-top: 8px; }
  .u-view img { display: block; max-width: 100%; max-height: 420px; border-radius: 8px; }
  .u-view a { display: inline-block; margin-top: 14px; margin-right: 16px; font-size: .875rem; color: var(--primary-color); }
`;

/* Design "Modern": boxes per room. Only added to the card when it is in use. */
const MODERN_STYLE = `
  .vc { container-type: inline-size; }
  .vc h2 { font-weight: 600; }
  .vc .rooms { gap: 8px; align-items: start; }
  @container (min-width: 700px) { .vc .rooms:not(.edit) { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  .vc .g { border: 0; border-radius: 12px; overflow: hidden; background: color-mix(in srgb, var(--primary-text-color) 5%, transparent); }
  .vc .box { border: 0; background: color-mix(in srgb, var(--primary-text-color) 5%, transparent); }
  .vc .detail { margin: 0; border-top: 1px solid var(--divider-color); border-radius: 0; background: none; }
`;

const CSS_ESCAPE = (value) => String(value).replace(/["\\]/g, "\\$&");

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
    this._doubts = {};
    this._log = null; // all readings, loaded while the list is open
    this._photos = {}; // chosen for the next reading, per meter
    this._view_photo = null; // the stored photo that is open
    this._logNote = null;
    this._meters = false; // the page for the meter readings is open
    this._folds = new Set(); // opened explanations and hints
    this._pref = null; // sorting chosen here, until Home Assistant reports it back
    this._sortMenu = false;
    this._edit = false; // radiators are being moved
    this._drag = null;
    this._sortNote = false;
    this._saving = false;
    this._update = updateBar(); // one element for the life of the card, every render puts it back on top
    this.attachShadow({ mode: "open" });
  }

  // ------------------------------------------------------------------ HA card API
  setConfig(config) {
    this._config = { show_timeline: true, hours: 24, sort: "default", design: "auto", view: "now", show_usage: true, ...config };
    this._view = null;
    this._meters = false;
    this._edit = false;
    this._sortMenu = false;
    this._sig = "";
    this._render();
  }

  connectedCallback() {
    liveCards.add(this);
    this.showUpdate();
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
    this._drag?.(); // the card goes away while a radiator is dragged
  }

  /** "New version available", also while there is no data or a meter reading is being typed. */
  showUpdate() {
    this._update.label(this._t());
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
    return 2 + n;
  }

  set hass(hass) {
    this._hass = hass;
    watchVersion(hass.connection);
    this._listen();
    this.toggleAttribute("dark", !!hass.themes?.darkMode);
    const data = this._data();
    const sig = JSON.stringify([data?.state, data?.rooms, data?.design, data?.features, data?.view, data?.due, this._lang()]);
    if (sig !== this._sig) {
      this._sig = sig;
      this.showUpdate(); // the language may have changed
      this._render();
    }
    if (data && this._needsUsage() && Date.now() - this._usageAt > 60 * 1000) this._loadUsage();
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
    const stored = st.attributes.view || {};
    // what was just chosen here counts until Home Assistant reports it back
    if (this._pref && JSON.stringify([this._pref.sort, this._pref.order]) === JSON.stringify([stored.sort, stored.order])) this._pref = null;
    const view = this._pref || { sort: stored.sort || "room", order: stored.order || [] };
    const sort = this._fixedSort() || view.sort;
    const rooms = ValveWatchCard.sortRooms(st.attributes.rooms || [], sort, view.order, this._lang());
    return {
      state: st.state, rooms, sort, view, total: st.attributes.total_rooms ?? rooms.length, design: st.attributes.card_design,
      features: st.attributes.features || [], due: st.attributes.meters_due || [],
    };
  }

  /** A sorting set in the card options wins over the one chosen on the card. */
  _fixedSort() {
    const sort = this._config?.sort;
    return ["room", "manual", "valve", "name"].includes(sort) ? sort : null;
  }

  static sortRooms(list, sort, order, lang) {
    const rooms = list.slice();
    const byName = (a, b) => a.localeCompare(b, lang);
    if (sort === "valve") rooms.sort((a, b) => (b.pct ?? -1) - (a.pct ?? -1));
    if (sort === "name") rooms.sort((a, b) => byName(a.name, b.name));
    // radiators without an area come last, otherwise as set up
    if (sort === "room") rooms.sort((a, b) => !a.area - !b.area || byName(a.area || "", b.area || ""));
    if (sort === "manual") {
      const at = (r) => (order.includes(r.key) ? order.indexOf(r.key) : order.length); // new ones go to the end
      rooms.sort((a, b) => at(a) - at(b));
    }
    return rooms;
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
    const ids = [...new Set(rooms.map((r) => r.valve_entity).filter(Boolean))];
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

  static buckets(valve, start, end, n) {
    const v = ValveWatchCard.integrate(valve, start, end, n, (s) => {
      const x = parseFloat(s);
      return Number.isFinite(x) ? x : null;
    });
    return v.sum.map((sum, i) => {
      const covered = v.cov[i] > 0;
      const avg = covered ? sum / v.cov[i] : null;
      return { from: start + i * v.size, to: start + (i + 1) * v.size, avg };
    });
  }

  // ------------------------------------------------------------------ consumption
  /** Water and Year only show up when they are set up in the integration. */
  _views() {
    if (this._config?.show_usage === false) return ["now"];
    const features = this._data()?.features || [];
    return ["now", "usage", ...["water", "year"].filter((f) => features.includes(f))];
  }

  _needsUsage() {
    return this._meters || this._shown() !== "now";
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
    if (this._needsUsage()) this._render();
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
        const money = v.cost === null ? "" : ` · ${this._eur(v.cost)}`;
        return `<div class="u-room"><span>${esc(names[key])}</span><span>${esc(`${this._kwh(v.kwh)}${money}`)}</span>
          <div class="bar"><i style="width:${Math.round((v.kwh / top) * 100)}%"></i></div></div>`;
      })
      .join("");

    const tips = u.tips.map((tip) => {
      if (tip.code === "top") return t.tip_room_top(names[tip.room], tip.percent);
      return t.tip_more(tip.percent);
    });
    if (u.rooms.some((r) => !r.sized)) tips.push(t.tip_sizes);

    const more = [];
    const main = this._period === "day" && p.previous_kwh !== null ? compare[0] : p.change !== null ? compare[0] : "";
    more.push(...compare.filter((x) => x !== main), t.heated(this._dur(p.heat_min)));
    if (this._period === "month" && u.fixed_per_year && u.price !== null) more.push(t.fixed(this._eur(u.fixed_per_year / 12)));
    if (!u.calibrated) more.push(t.rough);

    return `<div class="u">
      <div class="periods">${periods}</div>
      <div class="box"><div class="u-big"><b>${esc(approx + this._kwh(p.kwh))}</b>${p.cost === null ? "" : `<span>${esc(approx + this._eur(p.cost))}</span>`}</div>
        ${main ? `<div class="u-sub u-compare">${esc(main)}</div>` : ""}
        <div class="u-chart" title="${esc(t.chart_title)}">${chart}</div><div class="u-sub">${esc(t.chart_title)}</div></div>
      <div class="box"><h3>${esc(t.by_room)}</h3>${rooms}</div>
      ${tips.length ? this._fold("tips", t.tips_n(tips.length), `<ul class="u-tips">${tips.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`) : ""}
      ${this._fold("usage", t.more_info, more.map((x) => `<div class="u-sub">${esc(x)}</div>`).join(""))}
    </div>`;
  }

  /** A line that opens what is rarely needed. */
  _fold(key, label, content) {
    const open = this._folds.has(key);
    return `<div class="box"><button class="fold" data-fold="${key}" aria-expanded="${open}"><span>${esc(label)}</span><ha-icon icon="mdi:chevron-${open ? "up" : "down"}"></ha-icon></button>${
      open ? `<div>${content}</div>` : ""
    }</div>`;
  }

  // ------------------------------------------------------------------ page for all meter readings
  _metersBody(data) {
    const t = this._t();
    const u = this._usage;
    const head = `<div class="top"><h2>${esc(t.meters)}</h2><button class="btn u-close"><ha-icon icon="mdi:close"></ha-icon>${esc(t.meters_close)}</button></div>`;
    const water = data.features.includes("water");
    if (!u || (water && !u.water)) return `${head}<div class="empty">${esc(t.loading)}</div>`;
    const meter = (key, unit, reading, digits) => {
      const last = reading
        ? t.meter_last(`${this._num(reading[digits], 3)} ${unit}`, new Date(reading.ts).toLocaleDateString(this._lang()))
        : t.meter_none;
      return `<div class="box"><div class="row"><span>${esc(t["w_" + key])}</span><span class="u-sub">${esc(last)}</span></div>${this._meterField(key, unit, t["w_" + key])}</div>`;
    };
    const fields = [meter("heat", "kWh", u.reading, "kwh")];
    if (water) for (const key of ["warm", "cold"]) fields.push(meter(key, "m³", u.water.meters[key].reading, "m3"));
    return `<div class="u meters">${head}<div class="u-sub">${esc(t.meters_hint)}</div>${fields.join("")}
      <button class="u-save">${esc(t.meters_save)}</button>${this._logBlock()}</div>`;
  }

  _meterField(key, unit, label) {
    const t = this._t();
    const note = this._notes[key];
    const chosen = !!this._photos[key];
    return `<div class="u-meter" data-meter="${key}"><input type="text" inputmode="decimal" aria-label="${esc(label)} (${unit})" placeholder="${unit}" value="${esc(this._inputs[key] || "")}"><button class="u-photo ${chosen ? "on" : ""}" aria-label="${esc(t.photo_add)}" aria-pressed="${chosen}" title="${esc(t.photo_add)}"><ha-icon icon="${chosen ? "mdi:camera-check" : "mdi:camera-outline"}"></ha-icon></button></div>
      <div class="u-sub u-note">${esc(note ? t[note] : "")}</div>${this._doubtBlock(key, unit)}`;
  }

  /** The question about a reading that looks far too high. */
  _doubtBlock(key, unit) {
    const found = this._doubts[key];
    if (!found) return "";
    const t = this._t();
    const amount = (v) => `${this._num(v, 3)} ${unit}`;
    const button = (value, label) => `<button class="btn" data-value="${value}">${esc(label(amount(value)))}</button>`;
    return `<div class="u-doubt" data-meter="${key}" role="alert"><div class="note">${esc(t.doubt(amount(found.more)))}</div>${found.suggestion !== null ? button(found.suggestion, t.doubt_use) : ""}${button(found.value, t.doubt_keep)}</div>`;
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
    const year = [];
    const boxes = ["warm", "cold"]
      .map((key) => {
        const m = water.meters[key];
        if (m.per_year !== null) {
          const money = m.cost_per_year === null ? "" : ` · ${this._eur(m.cost_per_year)}`;
          year.push(`${t["w_" + key]}: ${t.per_year(`${this._m3(m.per_year)}${money}`)}`);
        }
        const body =
          m.amount === null
            ? `<div class="u-sub">${esc(t.water_need)}</div>`
            : `<div class="u-big"><b>${esc(this._m3(m.amount))}</b>${m.cost === null ? "" : `<span>${esc(this._eur(m.cost))}</span>`}</div>
               <div class="u-sub">${esc(t.per_day(this._num(m.litres_per_day, 0)))}</div>`;
        const since = m.amount === null ? "" : ` ${t.since_date(this._date(m.since))}`;
        return `<div class="box"><div class="u-sub">${esc(t["w_" + key] + since)}</div>${body}</div>`;
      })
      .join("");
    if (water.fixed_per_year) year.push(t.water_fixed(this._eur(water.fixed_per_year)));
    const lines = year.map((x) => `<div class="u-sub">${esc(x)}</div>`).join("");
    return `<div class="u">${boxes}${lines ? this._fold("water", t.year_projection, lines) : ""}</div>`;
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
    const line = (x) => `<div class="u-sub">${esc(x)}</div>`;
    const needed = y.total !== null ? line(t.year_needed(round(y.monthly_needed))) : "";
    const missing = y.missing.length ? line(t.year_missing(y.missing.map((key) => t["w_" + key]).join(", "))) : "";
    const how = (basis.length ? line(t.year_basis(basis.join(", "))) : "") + line(t.year_note);
    return `<div class="u"><div class="box">${head}${needed}${missing}</div><div class="box"><div class="u-table">${table}</div></div>${this._fold("year", t.year_how, how)}</div>`;
  }

  /** "12345", "12.345,5" and "12,345.5" are all fine. */
  static parseReading(text) {
    let s = String(text).replace(/[\s]|kwh|m³|m3/gi, "");
    if (s.includes(",") && s.lastIndexOf(",") > s.lastIndexOf(".")) s = s.replace(/\./g, "").replace(",", ".");
    else s = s.replace(/,/g, "");
    return /^\d+(\.\d+)?$/.test(s) ? Number(s) : null;
  }

  /** Saves what was typed, or with ``answer`` the one reading the user just confirmed. */
  async _saveAll(answer) {
    if (this._saving || !this._usage) return;
    this._saving = true;
    try {
      let saved = false;
      for (const key of answer ? [answer.key] : ["heat", "warm", "cold"]) {
        if (answer) saved = await this._saveReading(key, answer.value);
        else if (this._inputs[key]?.trim()) saved = (await this._saveReading(key)) || saved;
        else if (this._photos[key]) this._notes[key] = "meter_need";
      }
      if (saved) {
        this._usageAt = 0;
        await this._loadUsage();
        if (this._log) await this._loadLog();
      }
    } finally {
      this._saving = false;
    }
    this._render();
  }

  /** True if the reading was saved. */
  async _saveReading(key, confirmed) {
    const u = this._usage;
    const source = key === "heat" ? u : u.water?.meters[key];
    if (!source) return false;
    const last = key === "heat" ? source.reading?.kwh : source.reading?.m3;
    const value = confirmed ?? ValveWatchCard.parseReading(this._inputs[key]);
    delete this._doubts[key];
    if (value === null) this._notes[key] = "meter_bad";
    else if (last !== undefined && value < last) this._notes[key] = "meter_low";
    else {
      try {
        const answer = await this._hass.callWS({ type: "valve_watch/save_reading", meter: key, value, confirmed: confirmed !== undefined });
        if (!answer.saved) {
          delete this._notes[key];
          this._doubts[key] = { ...answer.doubt, value };
          return false;
        }
      } catch (err) {
        this._notes[key] = "meter_failed"; // the typed value stays
        return false;
      }
      this._inputs[key] = "";
      this._notes[key] = "meter_saved";
      const photo = this._photos[key];
      if (photo) {
        delete this._photos[key];
        const rows = (await this._hass.callWS({ type: "valve_watch/readings" })).readings;
        const row = rows.find((r) => r.meter === key && r.source === "manual" && !r.deleted && r.value === value);
        if (!row || (await this._sendPhoto(key, row.ts, photo))) this._notes[key] = "meter_photo_failed";
      }
      return true;
    }
    return false;
  }

  // ------------------------------------------------------------------ sorting
  async _setView(change) {
    const data = this._data();
    if (!data) return;
    const pref = { sort: data.view.sort, order: data.view.order, ...change };
    this._pref = pref;
    this._sortNote = false;
    this._render();
    try {
      await this._hass.callWS({ type: "valve_watch/set_view", ...change });
    } catch (err) {
      if (this._pref === pref) this._pref = null;
      this._sortNote = true;
      this._render();
    }
  }

  /** Move a radiator by one place with the keyboard. */
  _move(key, step) {
    const order = this._data().rooms.map((r) => r.key);
    const from = order.indexOf(key);
    const to = from + step;
    if (from < 0 || to < 0 || to >= order.length) return;
    order.splice(to, 0, ...order.splice(from, 1));
    this._setView({ sort: "manual", order });
    this.shadowRoot.querySelector(`.room[data-key="${CSS_ESCAPE(key)}"] .handle`)?.focus();
  }

  /** Drag with mouse or finger. The dragged box stays where it is in the page, the others move around it,
   * so the browser keeps sending the pointer events. */
  _startDrag(handle, ev) {
    if (this._drag || ev.button > 0) return;
    ev.preventDefault();
    const box = handle.closest(".g");
    const list = box.parentNode;
    const middle = (el) => el.getBoundingClientRect().top + el.getBoundingClientRect().height / 2;
    const move = (e) => {
      if (e.pointerId !== ev.pointerId) return;
      e.preventDefault();
      while (box.previousElementSibling && e.clientY < middle(box.previousElementSibling)) list.insertBefore(box.previousElementSibling, box.nextSibling);
      while (box.nextElementSibling && e.clientY > middle(box.nextElementSibling)) list.insertBefore(box.nextElementSibling, box);
    };
    const stop = (e) => {
      if (e && e.pointerId !== ev.pointerId) return;
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", stop);
      window.removeEventListener("pointercancel", stop);
      this._drag = null;
      box.classList.remove("lift");
      const order = [...list.querySelectorAll(".room")].map((el) => el.dataset.key);
      if (order.join() !== this._data()?.rooms.map((r) => r.key).join()) this._setView({ sort: "manual", order });
      else this._render();
    };
    this._drag = stop;
    box.classList.add("lift");
    window.addEventListener("pointermove", move, { passive: false });
    window.addEventListener("pointerup", stop);
    window.addEventListener("pointercancel", stop);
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
    if (!this._config || this._drag) return;
    const t = this._t();
    const data = this._data();
    const modern = !!data && this._design() === "modern";
    const view = data ? this._shown() : "now";
    const meters = !!data && this._meters;
    // do not rebuild the card under the cursor while the meter reading is typed
    if (meters && this.shadowRoot.activeElement?.tagName === "INPUT") return;
    let body;
    if (!data) body = `<div class="empty">${esc(t.no_entity)}</div>`;
    else if (meters) body = this._metersBody(data);
    else {
      const tabs =
        this._config.show_usage === false || this._edit
          ? ""
          : `<div class="tabs">${this._views()
              .map((v) => `<button data-view="${v}" class="${v === view ? "on" : ""}" aria-pressed="${v === view}">${esc(t["tab_" + v])}</button>`)
              .join("")}</div>`;
      const content =
        view === "water" ? this._waterBody() : view === "year" ? this._yearBody() : view === "usage" ? this._usageBody() : this._nowBody(data);
      body = `${this._header(data, view, modern)}${tabs}${content}`;
    }
    const scrolled = this.shadowRoot.querySelector(".u-log")?.scrollTop || 0;
    this.shadowRoot.innerHTML = `<style>${STYLE}${modern ? MODERN_STYLE : ""}</style><ha-card>${modern ? `<div class="vc">${body}</div>` : body}</ha-card><div class="tip"></div>`;
    this.shadowRoot.querySelector("ha-card").prepend(this._update);
    const log = this.shadowRoot.querySelector(".u-log");
    if (log) log.scrollTop = scrolled;
    this._bind();
  }

  _header(data, view, modern) {
    const t = this._t();
    const heating = data.rooms.filter((r) => r.heating).length;
    const warns = data.rooms.reduce((s, r) => s + r.warnings.length, 0);
    let summary = "";
    if (view === "now" && this._edit) summary = `<span class="meta">${esc(t.drag_hint)}</span>`;
    else if (view === "now" && modern) {
      const parts = [t.heating_of(heating, data.total), warns ? t.warn_n(warns) : ""];
      summary = `<span class="meta">${esc(parts.filter(Boolean).join(" · "))}</span>`;
    } else if (view === "now") {
      summary = `<div class="chips">${[
        `<span class="chip heat"><i></i>${esc(t.heating_of(heating, data.total))}</span>`,
        warns ? `<span class="chip warn"><i></i>${esc(t.warn_n(warns))}</span>` : "",
        !warns ? `<span class="chip quiet"><i></i>${esc(t.all_quiet)}</span>` : "",
      ].join("")}</div>`;
    }
    const meters =
      this._config.show_usage === false || this._edit
        ? ""
        : `<button class="btn u-meters ${data.due.length ? "due" : ""}"><ha-icon icon="mdi:counter"></ha-icon>${esc(t.meters)}</button>`;
    return `<div class="top"><div><h2>${esc(this._config.title || t.title)}</h2>${summary}</div>${meters}</div>`;
  }

  _sortTools(data) {
    const t = this._t();
    if (this._edit) return `<div class="tools"><button class="btn on u-done"><ha-icon icon="mdi:check"></ha-icon>${esc(t.done)}</button></div>`;
    const fixed = this._fixedSort();
    if (data.rooms.length < 2 || (fixed && fixed !== "manual")) return "";
    const reorder = data.sort === "manual" ? `<button class="btn u-reorder"><ha-icon icon="mdi:drag-horizontal-variant"></ha-icon>${esc(t.reorder)}</button>` : "";
    if (fixed) return `<div class="tools">${reorder}</div>`;
    const options = this._sortMenu
      ? ["room", "manual", "setup", "valve", "name"]
          .map((k) => `<button class="btn u-sort ${k === data.sort ? "on" : ""}" data-sort="${k}" aria-pressed="${k === data.sort}">${esc(t["sort_" + k])}</button>`)
          .join("")
      : "";
    return `<div class="tools">${this._sortMenu ? "" : reorder}<button class="btn u-sortmenu" aria-expanded="${this._sortMenu}" aria-label="${esc(t.sort_label)}"><ha-icon icon="mdi:sort-variant"></ha-icon>${
      esc(t["sort_" + data.sort])
    }</button></div>${options ? `<div class="tools">${options}</div>` : ""}`;
  }

  _nowBody(data) {
    const t = this._t();
    // by room: one box per area, with its name if it holds more than one radiator
    const groups = [];
    for (const r of data.rooms) {
      const last = groups[groups.length - 1];
      if (data.sort === "room" && !this._edit && r.area && last?.area === r.area) last.rooms.push(r);
      else groups.push({ area: r.area, rooms: [r] });
    }
    const boxes = groups
      .map(
        (g) =>
          `<div class="g">${g.rooms.length > 1 ? `<div class="gh">${esc(g.area)}</div>` : ""}${g.rooms.map((r) => this._room(r)).join("")}</div>`
      )
      .join("");
    const note = this._sortNote ? `<div class="note">${esc(t.sort_failed)}</div>` : "";
    return `${this._sortTools(data)}${note}<div class="rooms ${this._edit ? "edit" : ""}">${boxes}</div>`;
  }

  _room(r) {
    const t = this._t();
    const open = !this._edit && this._open.has(r.key);
    const off = r.mode === "off" || r.available === false;
    const state = r.warnings.length ? "warn" : off ? "off" : r.heating ? "heat" : "ok";
    const pct = r.pct === null || r.pct === undefined ? null : r.pct;
    // only what needs attention gets a second line
    const status = [];
    if (r.warnings.length) status.push(...r.warnings.map((code) => t["w_" + code] || code));
    else if (r.available === false) status.push(t.offline);
    else if (r.mode === "off") status.push(t.action_off);
    if (!status.length && r.heating) status.push(t.action_heating);
    const warn = r.warnings.length ? `<ha-icon class="warnmark" icon="mdi:alert-outline" title="${esc(t.warnings)}"></ha-icon>` : "";
    const temps =
      r.current === null || r.current === undefined
        ? ""
        : `${esc(this._num(r.current))}°${r.setpoint === null || r.setpoint === undefined ? "" : `<small>${esc(t.target(this._num(r.setpoint)))}</small>`}`;
    const inner = `<i class="st"></i>
      <span class="nm"><span class="name">${esc(r.name)}${warn}</span>${status.length ? `<span class="status">${esc(status.join(" · "))}</span>` : ""}</span>
      <span class="temps">${temps}</span>`;
    if (this._edit)
      return `<div class="room ${state}" data-key="${esc(r.key)}"><div class="head">${inner}<button class="handle" aria-label="${esc(t.drag(r.name))}"><ha-icon icon="mdi:drag-horizontal-variant"></ha-icon></button></div></div>`;
    return `<div class="room ${state} ${open ? "open" : ""}" data-key="${esc(r.key)}">
      <button class="head" aria-expanded="${open}">${inner}
        <span class="pct">${pct === null ? "–" : pct + " %"}<span class="bar" role="img" aria-label="${esc(t.valve_real)} ${pct ?? "–"} %"><i style="width:${pct ?? 0}%"></i></span></span>
      </button>
      <div class="detail">${open ? this._detail(r) + this._strip(r) : ""}</div>
    </div>`;
  }

  _strip(r) {
    if (this._config.show_timeline === false || !this._hist || !r.valve_entity) return "";
    const t = this._t();
    const h = this._hist;
    const n = 48;
    const series = h.series[r.valve_entity];
    if (!series || !series.length) return "";
    const buckets = ValveWatchCard.buckets(series, h.start, h.end, n);
    const locale = this._lang();
    const clock = (ms) => new Date(ms).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
    const bars = buckets
      .map((b, i) => {
        const tip =
          `${clock(b.from)}–${clock(b.to)} · ` +
          (b.avg === null ? t.tip_nodata : t.tip_avg(this._num(b.avg, 0)));
        const height = b.avg === null ? 1 : b.avg > 0 ? Math.max(2, Math.round((b.avg / 100) * 24)) : 2;
        const cls = b.avg === null ? "nodata" : b.avg > 0 ? "heat" : "";
        return `<b class="${cls}" style="height:${height}px" data-tip="${esc(tip)}"></b>`;
      })
      .join("");
    return `<div class="cap">${esc(t.timeline(h.hours))}</div><div class="strip">${bars}</div><div class="axis"><span>${esc(t.hours_ago(h.hours))}</span><span>${esc(t.now)}</span></div>`;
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
    const on = (selector, fn) => root.querySelectorAll(selector).forEach((el) => el.addEventListener("click", () => fn(el)));
    on(".u-meters", () => {
      this._meters = true;
      this._notes = {};
      this._doubts = {};
      this._render();
      this._loadUsage();
    });
    on(".u-close", () => {
      root.activeElement?.blur?.();
      this._meters = false;
      this._log = null;
      this._closePhoto();
      this._render();
    });
    on(".u-sortmenu", () => {
      this._sortMenu = !this._sortMenu;
      this._render();
    });
    on(".u-sort", (el) => {
      this._sortMenu = false;
      const sort = el.dataset.sort;
      const data = this._data();
      // the own order starts with what is on screen, ready to be moved
      this._edit = sort === "manual";
      this._setView(sort === "manual" && !data.view.order.length ? { sort, order: data.rooms.map((r) => r.key) } : { sort });
    });
    on(".u-reorder", () => {
      this._edit = true;
      this._render();
    });
    on(".u-done", () => {
      this._edit = false;
      this._render();
    });
    on(".fold", (el) => {
      const key = el.dataset.fold;
      if (!this._folds.delete(key)) this._folds.add(key);
      this._render();
    });
    root.querySelectorAll(".handle").forEach((handle) => {
      const key = handle.closest(".room").dataset.key;
      handle.addEventListener("pointerdown", (ev) => this._startDrag(handle, ev));
      handle.addEventListener("touchstart", (ev) => ev.stopPropagation(), { passive: true }); // no swiping to the next view
      handle.addEventListener("keydown", (ev) => {
        if (ev.key !== "ArrowUp" && ev.key !== "ArrowDown") return;
        ev.preventDefault();
        this._move(key, ev.key === "ArrowUp" ? -1 : 1);
      });
    });
    root.querySelectorAll("button.head").forEach((btn) => {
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
        this._sortMenu = false;
        this._notes = {};
        this._doubts = {};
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
      input.addEventListener("input", () => {
        this._inputs[key] = input.value;
        delete this._doubts[key]; // another value, the question no longer fits
        root.querySelector(`.u-doubt[data-meter="${key}"]`)?.remove();
      });
      input.addEventListener("keydown", (ev) => {
        if (ev.key !== "Enter") return;
        input.blur();
        this._saveAll();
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
    });
    root.querySelectorAll(".u-doubt button").forEach((btn) =>
      btn.addEventListener("click", () => this._saveAll({ key: btn.closest(".u-doubt").dataset.meter, value: Number(btn.dataset.value) }))
    );
    on(".u-save", () => {
      root.activeElement?.blur?.();
      this._saveAll();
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
              { value: "room", label: t.ed_sort_room },
              { value: "manual", label: t.ed_sort_manual },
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
      // read when the card picker opens, so it follows the language of Home Assistant
      get description() {
        const lang = document.querySelector("home-assistant")?.hass?.language || navigator.language || "en";
        return TEXT[lang.toLowerCase().startsWith("de") ? "de" : "en"].description;
      },
      preview: false,
    });
  }
}
// Without <home-assistant> (e.g. Cast) there is nothing to wait for
if (document.querySelector("home-assistant")) customElements.whenDefined("home-assistant").then(register);
else register();

console.info(`%c VALVE-WATCH-CARD %c ${VERSION} `, "color:#fff;background:#f47230;font-weight:700", "color:#f47230;background:#fff");
