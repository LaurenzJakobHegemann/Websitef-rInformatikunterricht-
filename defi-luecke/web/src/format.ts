import type { AccessClass } from './types';

const nf = new Intl.NumberFormat('de-DE');
const pf = new Intl.NumberFormat('de-DE', { maximumFractionDigits: 1, minimumFractionDigits: 1 });

export const fmtInt = (v: number | null | undefined): string =>
  v === null || v === undefined ? '–' : nf.format(Math.round(v));

/** Fraction 0..1 -> "12,3 %" (no-break space, so number and sign stay on one line) */
export const fmtPct = (v: number | null | undefined): string =>
  v === null || v === undefined ? '–' : `${pf.format(v * 100)}\u00a0%`;

export const fmtMeters = (v: number | null | undefined): string =>
  v === null || v === undefined ? '–' : `${nf.format(Math.round(v))}\u00a0m`;

export const fmtDec = (v: number | null | undefined): string =>
  v === null || v === undefined ? '–' : pf.format(v);

/** "2026-11-15" -> "15.11.2026"; anything else unchanged. */
export function fmtDate(v: string | null | undefined): string {
  if (!v) return 'unbekannt';
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(v);
  return m ? `${m[3]}.${m[2]}.${m[1]}` : v;
}

export const ACCESS_LABEL: Record<AccessClass, string> = {
  '24/7': 'rund um die Uhr',
  restricted: 'nur zu bestimmten Zeiten',
  unknown: 'Zeiten unbekannt',
};

const DAY: Record<string, string> = { Tu: 'Di', We: 'Mi', Th: 'Do', Su: 'So', PH: 'Feiertage', SH: 'Ferien', off: 'geschlossen' };
/** Opening hours of OpenStreetMap in German: "Mo-Sa 08:00-20:00; Su, PH off". */
export const fmtHours = (v: string): string =>
  v.replace(/^"|"$/g, '').replace(/\b(Tu|We|Th|Su|PH|SH|off)\b/g, (d) => DAY[d]);

/** Views: button text and what counts. */
const VIEWS: Record<string, { label: string; note: string }> = {
  all: {
    label: 'Tag',
    note: 'Alle öffentlichen Defis zählen, auch wenn ihre Zeiten unbekannt sind.',
  },
  night_strict: {
    label: 'Nacht (streng)',
    note: 'Es zählen nur Defis, die laut Eintrag rund um die Uhr zugänglich sind.',
  },
  night_optimistic: {
    label: 'Nacht (optimistisch)',
    note: 'Zusätzlich zählen Defis ohne Zeitangabe, die laut Eintrag außen hängen.',
  },
};
export const viewOf = (s: string) => VIEWS[s] ?? { label: s, note: '' };

/** Candidate places without a name carry their OSM tag as label (pipeline/optimize.py). */
const PLACE_LABEL: Record<string, string> = {
  'amenity=place_of_worship': 'Kirche oder Gebetshaus',
  'amenity=community_centre': 'Gemeindehaus',
  'amenity=townhall': 'Rathaus',
  'amenity=school': 'Schule',
  'amenity=fire_station': 'Feuerwehr',
  'amenity=bank': 'Bank',
  'amenity=pharmacy': 'Apotheke',
  'highway=bus_stop': 'Bushaltestelle',
  'leisure=sports_hall': 'Sporthalle',
  'shop=supermarket': 'Supermarkt',
};
export const placeLabel = (label: string | null): string =>
  label ? (PLACE_LABEL[label] ?? label) : 'Ort ohne Namen';

type Child = Node | string | null | undefined | false;
/** Tiny DOM helper; strings become text nodes, so data can never inject HTML. */
export function h<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  attrs: Record<string, string> | null = null,
  ...children: Child[]
): HTMLElementTagNameMap[K] {
  const el = document.createElement(tag);
  if (attrs) for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  for (const c of children) {
    if (c === null || c === undefined || c === false) continue;
    el.append(typeof c === 'string' ? document.createTextNode(c) : c);
  }
  return el;
}

/** Link to another site, opens in a new tab. */
export const extLink = (href: string, text: string, cls = ''): HTMLAnchorElement =>
  h('a', { href, target: '_blank', rel: 'noopener noreferrer', ...(cls && { class: cls }) }, text);

/** Only allow links to OSM objects. */
export function safeOsmUrl(url: string | null | undefined, id: number | null): string {
  if (url && /^https:\/\/www\.openstreetmap\.org\//.test(url)) return url;
  return id === null ? 'https://www.openstreetmap.org/' : `https://www.openstreetmap.org/node/${id}`;
}

/** Only allow https links (for additional AED sources). */
export function safeHttpUrl(url: string | null | undefined): string | null {
  return url && /^https:\/\//.test(url) ? url : null;
}
