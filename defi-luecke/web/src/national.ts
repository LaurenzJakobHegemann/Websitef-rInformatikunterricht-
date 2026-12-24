// Start page: how far is it to the next AED, everywhere in Germany (data: pipeline/national.py).
// Not an emergency tool: the data are incomplete, 112 comes first.
import './shell.ts';
import './national.css';

import { loadBase, meta, type View } from './national-data';
import { $, h, link } from './national-format';
import { select, setupAeds, setupMap, showGermany } from './national-map';
import { setupLegend } from './national-legend';
import { close as closeNear, setupNear } from './national-near';
import { renderInfo, setupPanel } from './national-panel';
import { setupSearch } from './national-search';
import { closeSheet, openSheet, setupSheet } from './national-sheet';
import { emit, on, radius, state } from './national-state';

const WALK_M_PER_MIN = 1.4 * 60; // same walking speed as in the pipeline (config/params.yaml)

const viewNote = (): (Node | string)[] =>
  ({
    all: ['Zählt alle öffentlich zugänglichen Defis, auch die mit Öffnungszeiten.'],
    night_strict: ['Zählt nur Defis, die sicher rund um die Uhr zugänglich sind.'],
    risk: [
      'Gebiete mit vielen älteren Menschen zählen mehr, denn dort sind mehr Herzstillstände zu erwarten. Das ist eine Näherung nach dem Alter (',
      link(meta.risk.url, 'Quelle'),
      '). ',
      link('methodik.html', 'So rechnen wir'),
    ],
  })[state.view];

function setupControls(): void {
  const distance = $<HTMLSelectElement>('sel-radius');
  const notes = () => {
    $('radius-note').textContent = `Geschätzter Fußweg. Hin und zurück etwa ${Math.round((2 * radius()) / WALK_M_PER_MIN)} Minuten.`;
    $('view-note').replaceChildren(...viewNote());
  };
  distance.append(...meta.radii_m.map((r, i) => h('option', { value: String(i) }, `${r} m`)));
  distance.value = String(state.radiusIdx);
  distance.addEventListener('change', () => {
    state.radiusIdx = +distance.value;
    emit('filter');
  });
  document.querySelectorAll<HTMLInputElement>('input[name="view"]').forEach((input) => {
    input.checked = input.value === state.view; // browsers restore the last choice on reload
    input.addEventListener('change', () => {
      state.view = input.value as View;
      emit('filter');
    });
  });
  on('filter', notes);
  notes();
}

/** The results are below the settings: bring them into view, and read them out unless the map has the focus. */
function showResults(): void {
  const body = $('panel-body');
  body.scrollTop += $('info').getBoundingClientRect().top - body.getBoundingClientRect().top + 8;
  if (!$('map').contains(document.activeElement)) document.querySelector<HTMLElement>('#info h2')?.focus({ preventScroll: true });
}

async function start(): Promise<void> {
  try {
    await loadBase();
  } catch (e) {
    $('info').replaceChildren(h('p', { class: 'callout' }, 'Die Daten konnten nicht geladen werden. Bitte lade die Seite neu.'));
    console.error(e);
    return;
  }
  setupSheet();
  setupControls();
  setupMap();
  setupLegend();
  setupPanel();
  setupSearch();
  setupNear();
  on('selection', () => {
    if (state.selected || state.near) openSheet();
    else closeSheet();
    showResults();
  });
  $('sheet-close').addEventListener('click', () => (state.near ? closeNear() : void select(null)));
  showGermany();
  await setupAeds();
  renderInfo();
  if (new URLSearchParams(location.search).get('locate') === '1') $('btn-locate').click();
}

void start();
