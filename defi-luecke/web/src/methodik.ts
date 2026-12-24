// Method page: fills numbers, tables and figures from data/de/meta.json and the brand colours.
import { aedSvg, COVERAGE, NAVY, NEAR, NEAR_BREAKS_M, ORANGE, WHITE } from './brand';
import { aedSign, gapSign, recSign } from './colors';
import { OPENAEDMAP_URL } from './config';
import { extLink, fmtDate, fmtDec, fmtInt, fmtMeters, fmtPct, h, safeHttpUrl } from './format';
import { fill, meta, type Meta, type Source } from './page';

const $ = (id: string) => document.getElementById(id)!;
const RADIUS = 300; // main value of the project, used for the examples on this page

// ---------------------------------------------------------------- numbers in the text

function numbers(m: Meta): Record<string, string> {
  const { totals, sources } = m;
  const i = m.radii_m.indexOf(RADIUS);
  const count = (kind: Source['kind']) => sources.filter((s) => s.kind === kind).length;
  return {
    radius: fmtMeters(RADIUS),
    cells: fmtInt(totals.cells),
    detour: fmtDec(m.detour_factor),
    ...Object.fromEntries(Object.entries(totals.cov).map(([view, rates]) => [`cov-${view}`, fmtPct(rates[i])])),
    ...Object.fromEntries(Object.entries(totals.aeds).map(([view, n]) => [`aeds-${view}`, fmtInt(n)])),
    osm: fmtInt(totals.osm),
    cases: fmtInt(Math.round(totals.cases / 100) * 100),
    k: fmtInt(m.recommendation.k),
    'rec-radius': fmtMeters(m.recommendation.radius_m),
    sources: `Alle ${sources.length} Quellen: OpenStreetMap, ${count('official')} amtliche Listen, ${count('web')} Web-Recherchen`,
    census: m.census_attribution,
    'census-date': m.census_date,
    boundaries: m.boundaries,
    hours: fmtInt(sources.reduce((sum, s) => sum + s.n_hours_filled, 0)),
    hints: fmtInt(m.hints.n),
    'hint-districts': fmtInt(m.hints.districts),
  };
}

// ---------------------------------------------------------------- tables

const AGES: Record<string, string> = {
  Unter18: 'unter 18 Jahre',
  a18bis29: '18 bis 29 Jahre',
  a30bis49: '30 bis 49 Jahre',
  a50bis64: '50 bis 64 Jahre',
  a65undaelter: 'ab 65 Jahre',
};
function riskTable(classes: Record<string, number>): HTMLElement {
  const row = ([key, value]: [string, number]) => h('tr', null, h('th', { scope: 'row' }, AGES[key] ?? key), h('td', null, fmtDec(value)));
  return h(
    'table',
    { class: 'risk' },
    h('caption', null, 'Geschätzte Reanimationen je 100.000 Einwohner und Jahr'),
    h('thead', null, h('tr', null, h('th', { scope: 'col' }, 'Alter'), h('th', { scope: 'col' }, 'Reanimationen'))),
    h('tbody', null, ...Object.entries(classes).map(row)),
  );
}

const KINDS: Source['kind'][] = ['osm', 'official', 'web'];
const COUNTS = { true: 'ja', verified: 'nur geprüfte', false: 'nein' };

/** On phones every row becomes a small card (style.css); the ARIA roles keep it a table for screen readers. */
function sourceTable(sources: Source[]): HTMLElement {
  const head = ['Quelle', 'Gebiet', 'Stand', 'Einträge', 'davon neu', 'zählt mit', 'Lizenz'];
  const row = (s: Source) => {
    // the OSM export itself is a large file, so link to the map that provides it
    const url = s.kind === 'osm' ? OPENAEDMAP_URL : safeHttpUrl(s.url);
    const cells = [s.area, fmtDate(s.snapshot), fmtInt(s.n_raw), fmtInt(s.n_after_dedupe), COUNTS[`${s.count_in_coverage}`], s.license];
    return h(
      'tr',
      { role: 'row' },
      h('th', { scope: 'row', role: 'rowheader' }, url ? extLink(url, s.name) : s.name),
      ...cells.map((text, i) => h('td', { role: 'cell', 'data-label': head[i + 1] }, text)),
    );
  };
  const sorted = KINDS.flatMap((kind) => sources.filter((s) => s.kind === kind));
  return h(
    'table',
    { role: 'table', 'aria-label': 'Quellen der Defi-Standorte' },
    h('thead', { role: 'rowgroup' }, h('tr', { role: 'row' }, ...head.map((t) => h('th', { scope: 'col', role: 'columnheader' }, t)))),
    h('tbody', { role: 'rowgroup' }, ...sorted.map(row)),
  );
}

// ---------------------------------------------------------------- figures (drawn to scale, constant markup)

const aedAt = (x: number, y: number, r: number, avail: 0 | 1 | 2): string =>
  `<circle cx="${x}" cy="${y}" r="${r + 2}" fill="${WHITE}"/>` +
  aedSvg(avail).replace('<svg ', `<svg x="${x - r}" y="${y - r}" width="${2 * r}" height="${2 * r}" `);

function figure(id: string, viewBox: string, label: string, svg: string, caption: string): void {
  const el = $(id);
  el.innerHTML = `<svg viewBox="${viewBox}" role="img" aria-label="${label}">${svg}</svg>`;
  el.append(h('figcaption', null, caption));
}

/** One cell, one AED 200 m away: straight line and assumed walk (path length = line x detour). */
function detourFigure(detour: number): void {
  const m = 1.4; // units per metre
  const line = 200;
  const walk = Math.round(line * detour);
  const [x0, x1, y] = [90, 90 + line * m, 140]; // start, AED
  const up = y - ((walk - line) / 2) * m;
  const color = NEAR[NEAR_BREAKS_M.findIndex((b) => walk <= b)];
  figure(
    'fig-detour',
    '0 48 480 206',
    `Vom Feld zum Defi sind es ${line} m Luftlinie und ${walk} m geschätzter Fußweg.`,
    `<rect x="${x0 - 50 * m}" y="${y - 50 * m}" width="${100 * m}" height="${100 * m}" fill="${color}"/>
     <path d="M${x0} ${y}H${x1}" stroke="${NAVY}" stroke-width="2.5" stroke-dasharray="7 6"/>
     <path d="M${x0} ${y}V${up}H${x1}V${y}" fill="none" stroke="${NAVY}" stroke-width="5" stroke-linejoin="round"/>
     <circle cx="${x0}" cy="${y}" r="7" fill="${NAVY}" stroke="${WHITE}" stroke-width="2.5"/>
     ${aedAt(x1, y, 15, 2)}
     <g fill="${NAVY}" font-size="22"><text x="${x1 - 105}" y="${up - 13}" text-anchor="middle" font-weight="600">Fußweg ${walk} m</text>
     <text x="${x1 - 105}" y="${y + 28}" text-anchor="middle">Luftlinie ${line} m</text>
     <text x="${x1 + 26}" y="${y + 7}">Defi</text><text x="20" y="238">Feld, 100 × 100 m</text></g>`,
    `Beispiel: ${fmtMeters(line)} Luftlinie × ${fmtDec(detour)} = ${fmtMeters(walk)} Fußweg. Bei der Entfernung ${fmtMeters(300)} zählt das Feld als versorgt, ` +
      `bei ${fmtMeters(200)} nicht. Umgekehrt entsprechen ${fmtMeters(300)} Fußweg etwa ${fmtMeters(300 / detour)} Luftlinie.`,
  );
}

/** Invented village on 100 m cells, coloured by the same rule as the map. */
function mapFigure(detour: number): void {
  const village = ['....##.......', '..#####.#....', '.########....', '.#########...', '..#####.##...', '...##...####.', '.........####', '..........##.'];
  const aeds: [number, number, 0 | 1 | 2][] = [[3.4, 2.6, 2], [6.7, 3.3, 0]];
  const s = 40;
  let cells = '';
  village.forEach((line, row) =>
    [...line].forEach((c, col) => {
      if (c === '.') return;
      const walk = Math.min(...aeds.map(([x, y]) => Math.hypot(x - col - 0.5, y - row - 0.5))) * 100 * detour;
      const [x, y] = [col * s, row * s];
      cells +=
        walk <= RADIUS
          ? `<rect x="${x + 1}" y="${y + 1}" width="${s - 2}" height="${s - 2}" fill="${NEAR[NEAR_BREAKS_M.findIndex((b) => walk <= b)]}"/>`
          : `<rect x="${x + 3}" y="${y + 3}" width="${s - 6}" height="${s - 6}" fill="${WHITE}" stroke="${ORANGE}" stroke-width="3.5"/>`;
    }),
  );
  figure(
    'fig-map',
    '0 0 520 320',
    'Ausgedachtes Dorf: blaue Felder rund um zwei Defis, Lücken am Rand, ein Vorschlag mitten in den Lücken und ein eigener Standort.',
    `<rect width="520" height="320" fill="#f3f6f8"/>
     <g fill="none" stroke="#dbe3ea" stroke-width="9"><path d="M-5 130C120 95 210 150 300 150S440 215 525 225"/><path d="M190-5C175 90 215 180 205 325"/><path d="M300 150C370 120 400 60 420-5"/></g>
     ${cells}
     <rect x="${10 * s - 1}" y="${6 * s - 1}" width="42" height="42" fill="${ORANGE}" stroke="${WHITE}" stroke-width="4"/>
     <text x="${10.5 * s}" y="${6.5 * s + 8}" text-anchor="middle" font-size="24" font-weight="700" fill="${NAVY}">1</text>
     ${aeds.map(([x, y, avail]) => aedAt(x * s, y * s, 14, avail)).join('')}
     <circle cx="270" cy="236" r="19" fill="${NEAR[3]}" opacity="0.75"/><circle cx="270" cy="236" r="9" fill="${NEAR[0]}" stroke="${WHITE}" stroke-width="3"/>`,
    `Ausgedachtes Beispiel, keine echten Daten. Jedes Feld ist 100\u00a0×\u00a0${fmtMeters(100)} groß, die gewählte Entfernung ist ${fmtMeters(RADIUS)}.`,
  );
}

function legend(): void {
  const box = (cls: string) => h('span', { class: `sign ${cls}`, 'aria-hidden': 'true' });
  const near = h('span', { class: 'sign-near', 'aria-hidden': 'true' }, ...NEAR.map((c) => h('i', { style: `background:${c}` })));
  const rows: [HTMLElement, string][] = [
    [aedSign('24/7'), 'Defi, rund um die Uhr zugänglich'],
    [aedSign('restricted'), 'Defi, nur zu bestimmten Zeiten'],
    [aedSign('unknown'), 'Defi, Zeiten unbekannt'],
    [aedSign('unknown', true), 'Zweiter Ring: nur aus einer amtlichen Liste bekannt (Kreisanalyse)'],
    [near, 'Versorgtes Feld: bis 100, 200, 300 und 500\u00a0m, je dunkler, desto näher (Deutschlandkarte)'],
    [gapSign(), 'Lücke: Hier wohnen Menschen, aber der nächste Defi ist zu weit weg'],
    [recSign(1), 'Vorschlag für einen neuen Defi'],
    [box('sign-hatch'), 'Kreis mit weiteren Defis, deren Standort wir nicht genau kennen'],
    [box('here'), 'Dein Standort'],
  ];
  $('signs').append(...rows.map(([sign, text]) => h('li', null, h('span', { class: 'sign-box' }, sign), text)));
  $('scale').append(
    h('div', { class: 'scale' }, h('span', null, 'wenige'), ...COVERAGE.map((c) => h('i', { style: `background:${c}` })), h('span', null, 'viele')),
  );
}

// ---------------------------------------------------------------- start

legend();
// the long source list starts folded on phones
if (window.matchMedia('(max-width: 760px)').matches) document.querySelector('.sources')?.removeAttribute('open');

meta
  .then((m) => {
    fill(numbers(m));
    detourFigure(m.detour_factor);
    mapFigure(m.detour_factor);
    $('risk-table').append(riskTable(m.risk.klassen));
    $('risk-link').setAttribute('href', safeHttpUrl(m.risk.url) ?? '#ansichten');
    $('deaths-link').setAttribute('href', safeHttpUrl(m.risk.url_sterbefaelle) ?? '#ansichten');
    $('source-table').append(sourceTable(m.sources));
    // figures and tables change the height above a jump mark, so go there again
    if (location.hash.length > 1) document.getElementById(location.hash.slice(1))?.scrollIntoView();
  })
  .catch(() => ($('meth-error').hidden = false)); // logged in page.ts
