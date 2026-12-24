// Texts about single things on the map: AEDs, 100 m cells, suggestions.
import { aedSvg, NEAR, NEAR_BREAKS_M } from './brand';
import type { CellHit } from './cells';
import { counts, type Aed, type Rec } from './national-data';
import { button, fmtDist, fmtInt, fmtPct, h, link, svg } from './national-format';
import { radius, state, type Selection } from './national-state';

export const ACCESS_TEXT = ['Zugangszeiten unbekannt', 'nur zu bestimmten Zeiten', 'rund um die Uhr'] as const;

const ACCESS_TAG: Record<string, string> = {
  yes: 'öffentlich',
  permissive: 'geduldet',
  customers: 'für Kunden und Gäste',
  permit: 'nur mit Erlaubnis',
  unknown: '',
  fixme: '',
};
const DAY: Record<string, string> = { Tu: 'Di', We: 'Mi', Th: 'Do', Su: 'So', PH: 'Feiertage', SH: 'Ferien', off: 'geschlossen' };

/** Opening hours of OpenStreetMap ("Mo-We 09:00-17:00; Su off") or plain text of a list, one entry per line. */
function hoursText(raw: string): string {
  const text = raw.replace(/^"|"$/g, '').trim();
  if (/^[A-Z][a-z]([-, ]|$)|^PH/.test(text) && !text.includes('Uhr')) {
    return text.replace(/\b(Tu|We|Th|Su|PH|SH|off)\b/g, (d) => DAY[d]).replace(/\s*;\s*/g, '\n');
  }
  return text
    .replace(/^Öffnungszeiten\s*:?\s*\n/, '')
    .replace(/[ \t]+/g, ' ')
    .replace(/\s*\n\s*/g, '\n')
    .replace(/([^\d\n:])\n(?=\d|geschlossen)/g, '$1: ')
    .replace(/ Uhr (?=(Mo|Di|Mi|Do|Fr|Sa|So)[a-z]*\b)/g, ' Uhr\n');
}

export const aedName = (a: Aed): string => a.location || 'Defibrillator';

export const accessLine = (a: Aed): HTMLElement =>
  h('span', { class: 'access' }, svg(aedSvg(a.avail)), ACCESS_TEXT[a.avail]);

/** Everything known about an AED as a definition list. */
export function aedFacts(a: Aed): HTMLElement {
  const row = (label: string, value: Node | string | null | undefined | false) =>
    value ? h('div', null, h('dt', null, label), h('dd', null, value)) : null;
  const tag = a.access ? (ACCESS_TAG[a.access] ?? a.access.replace(/^"|"$/g, '').replace(/_/g, ' ')) : '';
  const place = { yes: 'im Gebäude', no: 'draußen' }[a.indoor ?? ''];
  return h(
    'dl',
    { class: 'facts' },
    row('Zeiten', a.hours && a.hours !== '24/7' ? hoursText(a.hours) : a.avail === 2 ? null : 'nicht angegeben'),
    row('Zugang', tag),
    row('Lage', place),
    row('Betreiber', a.operator),
    row('Quelle', a.source.url && a.source.kind !== 'osm' ? link(a.source.url, a.source.name) : a.source.name),
    row('Eintrag', a.source.kind === 'osm' && a.id ? link(`https://www.openstreetmap.org/${a.id}`, 'in OpenStreetMap ansehen') : null),
  );
}

export function aedPopup(a: Aed): HTMLElement {
  const unchecked = !counts(a, 'all');
  return h(
    'div',
    { class: 'pop' },
    h('h3', null, aedName(a)),
    accessLine(a),
    aedFacts(a),
    unchecked
      ? h('p', { class: 'callout' }, 'Nur ein Suchtreffer, nicht geprüft. Zählt in keiner Zahl mit.')
      : !counts(a, state.view) && h('p', { class: 'callout' }, 'Zählt in der Ansicht „Nacht“ nicht mit.'),
  );
}

/** Coloured square as on the map: blue by distance, orange frame for a gap. */
function swatch(dist: number | null): HTMLElement {
  const k = dist !== null && dist <= radius() ? NEAR_BREAKS_M.findIndex((m) => dist <= m) : -1;
  return k < 0 ? h('span', { class: 'sw sw-gap' }) : h('span', { class: 'sw', style: `background:${NEAR[k]}` });
}

export function cellPopup(hit: CellHit | null, area: Selection | null, open: (s: Selection) => void): HTMLElement {
  const where = area && button('link', () => open(area), `${area.p.name} ansehen`);
  if (!hit) return h('div', { class: 'pop' }, h('p', null, 'Hier wohnt laut Zensus 2022 niemand.'), where);
  const reached = hit.dist !== null && hit.dist <= radius();
  return h(
    'div',
    { class: 'pop' },
    h('p', { class: 'pop-state' }, swatch(hit.dist), reached ? `Erreicht: höchstens ${radius()} m` : `Lücke: weiter als ${radius()} m`),
    h('p', { class: 'pop-dist' }, h('b', null, hit.dist === null ? 'über 6 km' : `ca. ${fmtInt(hit.dist)} m`), ' Fußweg zum nächsten Defi'),
    state.view === 'night_strict' && h('p', { class: 'note' }, 'Gezählt sind nur Defis, die rund um die Uhr zugänglich sind.'),
    h('p', null, `${fmtInt(hit.pop)} Einwohner auf 100 × 100 m (Zensus 2022)`),
    where,
  );
}

export function recPopup(r: Rec, recRadius: number): HTMLElement {
  const risk = state.view === 'risk';
  return h(
    'div',
    { class: 'pop' },
    h('h3', null, `Vorschlag ${r.rank}: ${r.label}`),
    h('p', null, h('b', null, `${fmtInt(r.added)} Menschen mehr`), ` hätten einen Defi in ${recRadius} m.`),
    h('p', null, `Mit den Vorschlägen 1 bis ${r.rank} wären es im Kreis ${fmtPct(r.rate)}${risk ? ' (nach Herzrisiko gewichtet)' : ''}.`),
    h('p', { class: 'note' }, 'Gerechnet, nicht vor Ort geprüft. Gemeint ist ein Feld von 100 × 100 m, kein bestimmtes Haus.'),
  );
}

/** Short text while hovering with the mouse. */
export const hoverText = (dist: number | null, pop: number): string =>
  `${dist === null ? 'über 6 km' : `ca. ${dist < 1000 ? `${dist} m` : fmtDist(dist)}`} zum nächsten Defi · ${fmtInt(pop)} Einwohner`;
