// Legend: always explains exactly what is visible now (areas, 1 km squares or 100 m cells).
import { aedSvg, COVERAGE, NEAR, NEAR_BREAKS_M } from './brand';
import { GRID_BREAKS_M, GRID_COLORS } from './cells';
import { $, button, fmtInt, h, svg } from './national-format';
import { breaks, onView, visible } from './national-map';
import { emit, on, radius, state } from './national-state';

/** Row of touching colour fields; the limits stand between the fields. */
function scale(colors: readonly string[], limits: string[], left: string, right: string): HTMLElement {
  return h(
    'div',
    { class: 'scale' },
    h('div', { class: 'scale-colors' }, ...colors.map((c) => h('span', { style: `background:${c}` }))),
    limits.length ? h('div', { class: 'scale-limits' }, ...limits.map((t) => h('span', null, t))) : null,
    h('div', { class: 'scale-ends' }, h('span', null, left), h('span', null, right)),
  );
}

const row = (symbol: HTMLElement, text: string) => h('li', null, symbol, h('span', null, text));
const box = (cls: string, text = '') => h('span', { class: `sw ${cls}`, 'aria-hidden': 'true' }, text);
const shortM = (m: number) => (m < 1000 ? String(m) : `${fmtInt(m / 1000)} km`);

/** Percent limits with just enough digits to tell them apart ("14 %" by day, "0,04 %" at night). */
function limitText(): string[] {
  const text = (digits: number) => breaks.map((b) => (b ? `${(b * 100).toFixed(digits).replace('.', ',')} %` : '0 %'));
  const clear = (t: string[]) => new Set(t).size === t.length && breaks.every((b, i) => !b || /[1-9]/.test(t[i]));
  return [0, 1].map(text).find(clear) ?? text(2);
}

function colorsOf(v: ReturnType<typeof visible>): { title: string; body: (Node | null)[] } {
  const r = radius();
  if (v.mode === 'cells') {
    const steps = NEAR_BREAKS_M.filter((m) => m <= r);
    return {
      title: 'Weg zum nächsten Defi, Felder von 100 × 100 m',
      body: [
        h(
          'ul',
          { class: 'rows' },
          ...steps.map((m, k) => row(h('span', { class: 'sw', style: `background:${NEAR[k]}`, 'aria-hidden': 'true' }), `bis ${m} m`)),
          row(box('sw-gap'), `Lücke: bewohnt, aber weiter als ${r} m`),
        ),
        h('p', { class: 'note' }, 'Wo kein Feld ist, wohnt niemand.'),
      ],
    };
  }
  if (v.mode === 'squares') {
    return {
      title: 'Weg zum nächsten Defi, Felder von 1 × 1 km',
      body: [
        scale(GRID_COLORS, GRID_BREAKS_M.map(shortM), 'nah', 'weit'),
        h('p', { class: 'note' }, 'Mittlerer Weg je Feld (in m oder km): Die Hälfte der Menschen dort hat es näher, die andere weiter. Wo kein Feld ist, wohnt niemand.'),
      ],
    };
  }
  return {
    title: `So viele Menschen haben einen Defi in ${r} m`,
    body: [
      scale(COVERAGE, limitText(), 'wenige', 'viele'),
      h('p', { class: 'note' }, `Farbgrenzen: Jede Farbe steht für ein Fünftel aller Kreise.${state.view === 'risk' ? ' Nach Herzrisiko gewichtet.' : ''}`),
    ],
  };
}

function render(): void {
  if (state.near) return; // the list of AEDs nearby has no coloured map
  const v = visible();
  const { title, body } = colorsOf(v);
  const symbols: (HTMLElement | false)[] = [
    v.recs && row(box('sw-rec', '1'), 'Vorschlag für einen neuen Defi'),
    ...(v.aeds
      ? v.aedAccess
        ? [
            row(svg(aedSvg(2)), 'Defi, rund um die Uhr zugänglich'),
            row(svg(aedSvg(1)), 'Defi, nur zu bestimmten Zeiten'),
            row(svg(aedSvg(0)), 'Defi, Zugangszeiten unbekannt'),
          ]
        : [row(svg(aedSvg(2)), 'vorhandener Defi')]
      : []),
    v.aeds && state.view === 'night_strict' && h('li', { class: 'note' }, 'Blasse Defis zählen nachts nicht mit.'),
    v.hatch && row(box('sw-hatch'), 'Hier gibt es weitere Defis, ihr Standort fehlt uns'),
  ];
  const choice =
    v.mode === 'cells'
      ? null
      : h(
          'div',
          { class: 'tabs', role: 'group', 'aria-label': 'Karte zeigt' },
          ...([[false, 'Gebiete'], [true, '1-km-Felder']] as const).map(([squares, text]) => {
            const b = button('tab', () => {
              if (state.squares === squares) return;
              const keyboard = b.matches(':focus-visible');
              state.squares = squares;
              emit('layers');
              render();
              if (keyboard) document.querySelector<HTMLElement>('.tab[aria-pressed="true"]')?.focus();
            }, text);
            b.setAttribute('aria-pressed', String(state.squares === squares));
            return b;
          }),
        );
  $('legend').replaceChildren(
    ...[
      h('h2', null, title),
      choice,
      ...body,
      symbols.some(Boolean) ? h('ul', { class: 'rows' }, ...symbols) : null,
      v.mode === 'cells' ? null : h('p', { class: 'note' }, 'Näher heranzoomen zeigt einzelne Felder von 100 × 100 m.'),
      layerChoice(),
    ].filter((x): x is HTMLElement => !!x),
  );
  renderKey(v);
}

/** Switches for AEDs and suggestions, folded away because they are rarely needed. */
let layersOpen = false;
function layerChoice(): HTMLElement {
  const check = (label: string, key: 'showAeds' | 'showRecs') => {
    const input = h('input', { type: 'checkbox' });
    input.checked = state[key];
    input.addEventListener('change', () => {
      state[key] = input.checked;
      emit('layers');
      renderKey(visible());
    });
    return h('label', { class: 'check' }, input, label);
  };
  const box = h('details', { class: 'layers' }, h('summary', null, 'Ebenen ein- und ausblenden'), check('vorhandene Defis', 'showAeds'), check('Vorschläge für neue Defis', 'showRecs'));
  box.open = layersOpen;
  box.addEventListener('toggle', () => (layersOpen = box.open));
  return box;
}

/** One line on the map for whenever the full legend is out of sight (always on phones). */
function renderKey(v: ReturnType<typeof visible>): void {
  const r = radius();
  const bar = (colors: readonly string[]) => h('span', { class: 'key-bar' }, ...colors.map((c) => h('i', { style: `background:${c}` })));
  const parts: (Node | string)[] =
    v.mode === 'cells'
      ? [bar(NEAR.filter((_, k) => NEAR_BREAKS_M[k] <= r)), `bis ${r} m`, box('sw-gap'), 'Lücke']
      : v.mode === 'squares'
        ? ['nah', bar(GRID_COLORS), 'weit zum Defi']
        : ['wenige', bar(COVERAGE), `viele mit Defi in ${r} m`];
  $('map-key').replaceChildren(...parts);
}

export function setupLegend(): void {
  render();
  on('filter', render);
  on('selection', render);
  onView(render);
  new IntersectionObserver(([e]) => $('map-key').classList.toggle('spare', e.intersectionRatio > 0.5), {
    root: $('panel-body'),
    threshold: [0, 0.5, 1],
  }).observe($('legend'));
}
