// Results in the panel: Germany, a state, a district or a municipality.
import { hintOverview, hintSection } from './hints';
import { kreisOf, laender, meta, type AreaProps } from './national-data';
import { $, button, fmtDate, fmtInt, fmtPct, h, link, outOf, pct } from './national-format';
import { goTo, select, sourceKinds } from './national-map';
import { closeSheet, setSheetHead } from './national-sheet';
import { on, radius, rateOf, state, type Selection } from './national-state';

const QUESTION = 'Wie weit ist es zum nächsten Defi?';
const metres = (m: number | null) => (m === null ? '–' : `${fmtInt(m)} m`);

/** The result as one sentence. */
function headline(p: AreaProps): string {
  const rate = rateOf(p);
  if (rate === null) return 'Hier wohnt laut Zensus 2022 niemand.';
  const r = radius();
  if (state.view === 'risk') return `Nach Herzrisiko gewichtet haben ${fmtPct(rate)} einen Defi in ${r} m.`;
  const night = state.view === 'night_strict';
  if (rate === 0) return `${night ? 'Nachts hat' : 'Laut Karte hat'} hier niemand einen Defi in ${r} m.`;
  const share = outOf(rate);
  const verb = share.startsWith('1 von') || share.startsWith('weniger') ? 'hat' : 'haben';
  return night ? `Nachts ${verb} ${share} Menschen einen Defi in ${r} m.` : `${share[0].toUpperCase()}${share.slice(1)} Menschen ${verb} einen Defi in ${r} m.`;
}
/** The same in few words for the head of the bottom sheet. */
function shortResult(p: AreaProps): string {
  const rate = rateOf(p);
  if (rate === null) return 'Hier wohnt niemand';
  const target = `mit Defi in ${radius()} m`;
  if (state.view === 'risk') return `${fmtPct(rate)} ${target} (Herzrisiko)`;
  return `${state.view === 'night_strict' ? 'nachts ' : ''}${outOf(rate)} ${target}`;
}

/** What the weighting by risk changes. */
function riskNote(p: AreaProps): HTMLElement | null {
  const rate = rateOf(p);
  const plain = rateOf(p, 'all');
  if (state.view !== 'risk' || rate === null || plain === null) return null;
  const where = Math.abs(rate - plain) < 0.0005 ? 'genauso oft' : rate < plain ? 'etwas seltener' : 'etwas öfter';
  return h('p', null, `Ohne Gewichtung sind es ${fmtPct(plain)}. Menschen mit hohem Risiko wohnen hier also ${where} nahe an einem Defi.`);
}

/** Heading with a cross to go back. On phones the head of the bottom sheet takes over. */
export function infoHead(backLabel: string, onBack: () => void, ...title: (Node | string)[]): HTMLElement {
  return h('div', { class: 'info-head' }, h('h2', { tabindex: '-1' }, ...title), button('close', onBack, h('span', { class: 'sr-only' }, backLabel)));
}

function numbers(p: AreaProps): HTMLElement {
  const listed = p.aeds.all - p.osm;
  const card = (value: string, ...text: (string | false)[]) => h('div', null, h('dd', null, value), h('dt', null, ...text));
  return h(
    'dl',
    { class: 'numbers' },
    card(metres(p.med[state.view]), 'mittlerer Weg: Die Hälfte der Menschen hat es näher, die andere weiter'),
    state.view === 'night_strict'
      ? card(fmtInt(p.aeds.night_strict), `Defis sind sicher rund um die Uhr zugänglich, von ${fmtInt(p.aeds.all)} insgesamt`)
      : card(fmtInt(p.aeds.all), p.aeds.all === 1 ? 'Defi' : 'Defis', listed > 0 && `, davon ${fmtInt(listed)} ${sourceKinds()}`),
    card(fmtInt(p.pop), 'Einwohner (Zensus 2022)'),
    p.cases < 1
      ? card('unter 1', 'weniger als eine Reanimation im Jahr, geschätzt')
      : card(fmtInt(p.cases), `${Math.round(p.cases) === 1 ? 'Reanimation' : 'Reanimationen'} im Jahr, geschätzt`),
  );
}

/** Share of people for every distance and view; the current choice is marked. */
function table(p: AreaProps): HTMLElement {
  const views = [['all', 'Tag'], ['night_strict', 'Nacht'], ['risk', 'Herzrisiko']] as const;
  return h(
    'table',
    null,
    h('caption', null, 'Anteil der Menschen mit einem Defi in der Nähe'),
    h('thead', null, h('tr', null, h('th', { scope: 'col' }, 'Fußweg'), ...views.map(([, t]) => h('th', { scope: 'col' }, t)))),
    h(
      'tbody',
      null,
      ...meta.radii_m.map((r, i) =>
        h(
          'tr',
          null,
          h('th', { scope: 'row' }, `bis ${r} m`),
          ...views.map(([v]) => h('td', i === state.radiusIdx && v === state.view ? { class: 'current' } : null, fmtPct(p.cov[v][i]))),
        ),
      ),
    ),
  );
}

const casesNote = (): HTMLElement =>
  h(
    'p',
    { class: 'note' },
    'Reanimationen sind Versuche, Menschen nach einem Herzstillstand wiederzubeleben, hier außerhalb des Krankenhauses. Die Zahl ist eine Näherung aus dem Alter der Einwohner. Quelle: ',
    link(meta.risk.url, meta.risk.quelle),
  );

const caveat = (): HTMLElement =>
  h(
    'p',
    { class: 'callout' },
    `Die Karte zeigt nur eingetragene Defis (Datenstand ${fmtDate(meta.sources[0].snapshot)}). Die echte Versorgung ist eher besser. `,
    link('methodik.html', 'So rechnen wir'),
  );

/** What the suggestions of a district achieve together, and where they are. */
function suggestions(p: AreaProps): HTMLElement | null {
  const risk = state.view === 'risk';
  const recs = (risk ? p.recs_risk : p.recs) ?? [];
  if (!recs.length) return null;
  const { radius_m } = meta.recommendation;
  const before = p.cov[risk ? 'risk' : 'all'][meta.radii_m.indexOf(radius_m)];
  const people = recs.reduce((sum, r) => sum + r.added, 0);
  return h(
    'section',
    null,
    h('h3', null, 'Wo ein neuer Defi am meisten bringt'),
    h(
      'p',
      null,
      `Mit ${recs.length} neuen Defis an diesen Stellen steigt der Anteil${risk ? ', nach Herzrisiko gewichtet,' : ''} von `,
      pct(before),
      ' auf ',
      h('b', null, pct(recs[recs.length - 1].rate)),
      `. Dann hätten ${fmtInt(people)} Menschen mehr einen Defi in ${radius_m} m.`,
    ),
    h(
      'ol',
      { class: 'recs' },
      ...recs.map((r) =>
        h(
          'li',
          null,
          button(
            'rec-row',
            () => {
              closeSheet();
              goTo(r.lat, r.lon, 15);
            },
            h('span', { class: 'sw sw-rec', 'aria-hidden': 'true' }, String(r.rank)),
            h('span', null, r.label),
            h('span', { class: 'num' }, `+${fmtInt(r.added)} Menschen`),
          ),
        ),
      ),
    ),
    h(
      'p',
      { class: 'note' },
      `Gerechnet für ${radius_m} m${state.view === 'night_strict' ? ' am Tag' : ''}, nicht vor Ort geprüft. Jede Nummer steht für ein Feld von 100 × 100 m.`,
      risk && ' Die Reihenfolge richtet sich nach dem Herzrisiko, nicht nach der Zahl der Menschen.',
    ),
  );
}

function ranking(): HTMLElement {
  const states = laender.features.map((f) => f.properties).sort((a, b) => (rateOf(b) ?? 0) - (rateOf(a) ?? 0));
  const best = rateOf(states[0]) || 1;
  return h(
    'section',
    null,
    h('h3', null, 'Bundesländer im Vergleich'),
    h(
      'ol',
      { class: 'ranking' },
      ...states.map((p) =>
        h(
          'li',
          null,
          button(
            '',
            () => void select({ p, level: 'land' }),
            h('span', null, p.name),
            pct(rateOf(p)),
            h('span', { class: 'bar', style: `width:${((100 * (rateOf(p) ?? 0)) / best).toFixed(1)}%`, 'aria-hidden': 'true' }),
          ),
        ),
      ),
    ),
    h('p', { class: 'note' }, 'Unterschiede zeigen auch, wie fleißig dort Defis eingetragen wurden.'),
  );
}

function overview(): (HTMLElement | null)[] {
  const p = meta.totals;
  return [
    h('h2', { tabindex: '-1' }, 'Deutschland'),
    h('p', { class: 'headline' }, headline(p)),
    riskNote(p),
    numbers(p),
    caveat(),
    table(p),
    casesNote(),
    ranking(),
    hintOverview((k) => void select({ p: k, level: 'kreis' })),
  ];
}

function details({ p, level }: Selection): (Node | null)[] {
  const parent = level === 'gemeinde' ? kreisOf(p.ags) : undefined;
  const night = state.view === 'night_strict' && p.cov.night_optimistic[state.radiusIdx];
  const heading = [
    infoHead('Zurück zu Deutschland', () => void select(null), p.name, ' ', h('small', null, level === 'land' ? 'Bundesland' : p.type)),
    h('p', { class: 'headline' }, headline(p)),
    riskNote(p),
  ];
  const toParent = parent && h('p', null, `${parent.type} `, button('link', () => void select({ p: parent, level: 'kreis' }), parent.name), `: ${fmtPct(rateOf(parent))}`);
  if (!p.pop) return [...heading, toParent ?? null];
  return [
    ...heading,
    numbers(p),
    toParent ?? null,
    night ? h('p', { class: 'note' }, `Zählt man Defis im Freien ohne Zeitangabe mit, sind es nachts ${fmtPct(night)}.`) : null,
    caveat(),
    level === 'kreis' ? suggestions(p) : null,
    level === 'kreis' ? hintSection(p.ags) : null,
    table(p),
    casesNote(),
    p.ags === '07231' ? h('p', null, link('kreis.html', 'Ausführliche Analyse für diesen Landkreis')) : null,
  ];
}

export function renderInfo(): void {
  if (state.near) return; // national-near.ts shows its list
  const s = state.selected;
  const parts = s ? details(s) : overview();
  $('info').replaceChildren(...parts.filter((x): x is HTMLElement => !!x));
  if (s) setSheetHead(s.p.name, shortResult(s.p), true);
  else setSheetHead(QUESTION, `Deutschland: ${shortResult(meta.totals)}`, false);
}

export function setupPanel(): void {
  renderInfo();
  on('filter', renderInfo);
  on('selection', renderInfo);
}
