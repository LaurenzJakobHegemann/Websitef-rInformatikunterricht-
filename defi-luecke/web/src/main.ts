// District analysis (kreis.html): map, settings and results for one district.
// All numbers come ready-made from the pipeline (web/public/data/<region>/); see src/data.ts.
import L from 'leaflet';
import './style.css';
import './shell.ts';

import { COVERAGE, NAVY, NO_DATA, ORANGE, WHITE } from './brand';
import { aedSign, colorFor, gapSign, recSign } from './colors';
import { TILE_ATTRIBUTION, TILE_MAX_ZOOM, TILE_URL } from './config';
import { DataError, loadGaps, loadRegion, loadRegions, type RegionData } from './data';
import {
  ACCESS_LABEL,
  extLink,
  fmtDate,
  fmtDec,
  fmtHours,
  fmtInt,
  fmtMeters,
  fmtPct,
  h,
  placeLabel,
  safeHttpUrl,
  safeOsmUrl,
  viewOf,
} from './format';
import { setupNearby } from './nearby';
import type { AccessClass, AedProps, Metric, MuniProps, Recommendation } from './types';

// Old addresses: both text pages used to be part of this page (kreis.html#/melden).
const moved = /^#\/(melden|methodik)$/.exec(location.hash);
if (moved && !window.__DEFI_DATA__) location.replace(`${moved[1]}.html`);

const $ = <T extends HTMLElement>(id: string): T => document.getElementById(id) as T;

// ------------------------------------------------------------------ state
type Level = 'municipality' | 'vg' | 'district';
type LayerKey = 'aeds' | 'gaps' | 'recs';

const state = {
  data: null as RegionData | null,
  radius: 300,
  scenario: 'all',
  variant: 'A',
  k: 5,
  selected: null as string | null, // municipality AGS
  layers: { aeds: true, gaps: false, recs: false } as Record<LayerKey, boolean>,
};

function metricFor(level: Level, id: string, radius = state.radius): Metric | undefined {
  return state.data?.metrics.levels[level]?.[id]?.radii[String(radius)]?.[state.scenario];
}
const muniName = (ags: string): string => state.data?.metrics.levels.municipality[ags]?.name ?? ags;

/** The selected municipality, or the whole district. */
function scope(): { level: 'municipality' | 'district'; id: string } {
  return state.selected
    ? { level: 'municipality', id: state.selected }
    : { level: 'district', id: state.data?.meta.district_id ?? '' };
}

/** Suggestions for the current scope. They are calculated for the view "Tag" only. */
function recsInScope(): Recommendation[] {
  const { level, id } = scope();
  const items = state.data?.recommendations[level]?.[state.variant]?.[id]?.[String(state.radius)]?.all ?? [];
  return level === 'district' ? items.filter((r) => r.rank <= state.k) : items;
}

// -------------------------------------------------------------------- map
const map = L.map('map', { minZoom: 7, maxZoom: TILE_MAX_ZOOM, zoomSnap: 0.1, zoomControl: false }).setView([50, 7], 9);
L.control.zoom({ position: 'topright', zoomInTitle: 'Vergrößern', zoomOutTitle: 'Verkleinern' }).addTo(map);
L.tileLayer(TILE_URL, { maxZoom: TILE_MAX_ZOOM }).addTo(map);
map.attributionControl
  .setPrefix(false)
  .addAttribution(`${TILE_ATTRIBUTION}<span class="att-more">, amtliche Defi-Liste, Einwohner: © Destatis, Grenzen: © GeoBasis-DE/BKG</span>`);
map.getContainer().addEventListener('keydown', (e) => {
  if (e.key !== 'Escape') return;
  const inside = (e.target as Element).closest('.leaflet-popup');
  map.closePopup();
  if (inside) map.getContainer().focus();
});
for (const [name, z] of [['cells', '410'], ['outline', '420']] as const) {
  const pane = map.createPane(name);
  pane.style.zIndex = z;
  pane.style.pointerEvents = 'none';
}

interface AedMarker {
  marker: L.Marker;
  props: AedProps;
  lat: number;
  lon: number;
  listed: boolean; // from an official list, not in OpenStreetMap
}
let muniLayer: L.GeoJSON | null = null;
let aeds: AedMarker[] = [];
let gapCount: number | null = null; // cells on the map, null = none loaded
let gapsToken = 0;
const outline = L.layerGroup().addTo(map);
const layers: Record<LayerKey, L.LayerGroup> = { aeds: L.layerGroup(), gaps: L.layerGroup(), recs: L.layerGroup() };
let nearby: { isPicking: () => boolean } | null = null;

const legend = new L.Control({ position: 'bottomleft' });
legend.onAdd = () => h('div', { class: 'legend', id: 'legend' });
legend.addTo(map);

function renderLegend(): void {
  const el = $('legend');
  if (state.layers.gaps) {
    el.replaceChildren(
      h(
        'p',
        { class: 'legend-row' },
        gapSign(),
        h('span', null, `bewohnt, ${state.scenario === 'all' ? '' : 'nachts '}kein Defi in ${fmtMeters(state.radius)}`),
      ),
    );
    return;
  }
  const missing = state.data?.municipalities.features.some(
    (f) => typeof metricFor('municipality', f.properties.ags)?.coverage_rate !== 'number',
  );
  el.replaceChildren(
    h('p', null, `Menschen mit Defi in ${fmtMeters(state.radius)}`),
    h(
      'div',
      { class: 'legend-scale', role: 'img', 'aria-label': 'Farbskala von Orange (0 bis 20 %) bis Dunkelblau (80 bis 100 %)' },
      ...COVERAGE.map((c) => h('span', { style: `background:${c}` })),
    ),
    h('div', { class: 'legend-ticks', 'aria-hidden': 'true' }, ...['0', '20', '40', '60', '80', '100 %'].map((t) => h('span', null, t))),
    ...(missing ? [h('p', { class: 'legend-row' }, h('span', { class: 'swatch', style: `background:${NO_DATA}` }), 'keine Angabe')] : []),
  );
}

/** Areas fade out as the background map gets more useful; the 100 m cells replace them. */
function areaStyle(ags: string): L.PathOptions {
  const z = map.getZoom();
  const cells = state.layers.gaps;
  return {
    fillColor: colorFor(metricFor('municipality', ags)?.coverage_rate),
    fillOpacity: cells ? 0 : z < 11 ? 0.82 : z < 12.5 ? 0.62 : z < 14 ? 0.4 : 0.2,
    color: cells ? NAVY : WHITE,
    opacity: cells ? 0.35 : 0.9,
    weight: 1,
  };
}
const tooltipText = (p: MuniProps): string => `${p.name}: ${fmtPct(metricFor('municipality', p.ags)?.coverage_rate)}`;

function refreshAreas(): void {
  muniLayer?.eachLayer((layer) => {
    const path = layer as L.Polygon & { feature: GeoJSON.Feature<GeoJSON.Geometry, MuniProps> };
    path.setStyle(areaStyle(path.feature.properties.ags));
    path.setTooltipContent(tooltipText(path.feature.properties));
  });
  renderLegend();
}

function buildAreas(data: RegionData): void {
  muniLayer?.remove();
  muniLayer = L.geoJSON(data.municipalities, {
    style: (f) => areaStyle((f?.properties as MuniProps).ags),
    onEachFeature: (f, layer) => {
      const p = f.properties as MuniProps;
      layer.bindTooltip(tooltipText(p), { sticky: true, direction: 'top', offset: [0, -6] });
      layer.on('click', () => {
        if (!nearby?.isPicking()) select(p.ags, false);
      });
    },
  }).addTo(map);
  // The tooltips would turn every area into a tab stop (Chrome). Search and table do that job.
  muniLayer.eachLayer((l) => (l as L.Path).getElement()?.setAttribute('tabindex', '-1'));
}

/** Size of the signs follows the zoom, so the district view stays readable. */
function onZoom(): void {
  const z = map.getZoom();
  const { style } = map.getContainer();
  style.setProperty('--aed', `${z < 10.5 ? 13 : z < 12 ? 16 : z < 14 ? 19 : 23}px`);
  style.setProperty('--reach', `${z < 12 ? 4 : 10}px`);
  refreshAreas();
}
map.on('zoomend', onZoom);

// ------------------------------------------------------------------- AEDs
function kv(rows: [string, string | null | undefined | false][]): HTMLElement {
  return h('dl', { class: 'kv' }, ...rows.flatMap(([k, v]) => (v ? [h('dt', null, k), h('dd', null, v)] : [])));
}

function aedPopup(p: AedProps, listed: boolean): HTMLElement {
  const meta = state.data?.meta;
  const list = meta?.external_sources?.find((s) => s.name === p.source || s.key === p.source);
  const url = listed ? safeHttpUrl(p.source_url) : safeOsmUrl(p.osm_url, p.osm_id);
  const source = p.source ?? 'OpenStreetMap';
  return h(
    'div',
    null,
    h('h3', null, p.defibrillator_location ?? 'Defi ohne Ortsbeschreibung'),
    h('p', { class: 'popup-access' }, aedSign(p.access_class, listed), h('span', null, ACCESS_LABEL[p.access_class])),
    kv([
      ['Zeiten', p.opening_hours && p.opening_hours !== '24/7' && fmtHours(p.opening_hours)],
      ['Lage', p.indoor === 'yes' ? 'im Gebäude' : p.indoor === 'no' ? 'außen' : p.indoor],
      ['Ebene', p.level],
      ['Betreiber', p.operator],
      ['Hinweis', p.description],
      ['Zuletzt geprüft', (p.check_date ?? p.survey_date) && fmtDate(p.check_date ?? p.survey_date)],
    ]),
    !p.is_public && h('p', { class: 'hint' }, 'Nicht öffentlich zugänglich, zählt deshalb nicht mit.'),
    !p.in_region && h('p', { class: 'hint' }, 'Liegt außerhalb des Landkreises, zählt für die Wege aber mit.'),
    p.in_coverage === false && h('p', { class: 'hint' }, 'Zählt in der Auswertung noch nicht mit.'),
    h(
      'p',
      { class: 'hint' },
      'Quelle: ',
      url ? extLink(url, source) : source,
      `, Stand ${fmtDate(listed ? (list?.retrieved_date ?? meta?.snapshot_date) : meta?.snapshot_date)}`,
    ),
  );
}

function buildAeds(data: RegionData): void {
  layers.aeds.clearLayers();
  aeds = data.aeds.features.flatMap((f) => {
    if (f.geometry.type !== 'Point') return [];
    const props = f.properties;
    const [lon, lat] = f.geometry.coordinates;
    const listed = !props.osm_url;
    const name = `Defi, ${ACCESS_LABEL[props.access_class]}: ${props.defibrillator_location ?? 'ohne Ortsbeschreibung'}`;
    const marker = L.marker([lat, lon], {
      icon: L.divIcon({ className: 'mark', html: aedSign(props.access_class, listed), iconSize: [30, 30], popupAnchor: [0, -8] }),
      title: name,
      alt: name,
    }).bindPopup(() => aedPopup(props, listed), { maxWidth: 290 });
    layers.aeds.addLayer(marker);
    return [{ marker, props, lat, lon, listed }];
  });
}

/** Devices that do not count in the current view stay visible, but pale. */
function refreshAeds(): void {
  for (const { marker, props } of aeds) marker.setOpacity(props.scenarios.includes(state.scenario) ? 1 : 0.35);
}

function renderAedKey(data: RegionData): void {
  const { by_access_class: by } = data.meta.aed_stats;
  const lists = (data.meta.external_sources ?? []).filter((s) => s.count > 0);
  const row = (access: AccessClass) =>
    h('li', null, aedSign(access), h('span', null, `${ACCESS_LABEL[access]} (${fmtInt(by[access])})`));
  $('aed-key').replaceChildren(
    row('24/7'),
    row('restricted'),
    row('unknown'),
    ...lists.map((s) =>
      h(
        'li',
        null,
        aedSign('unknown', true),
        h('span', null, `mit Ring: nur in einer amtlichen Liste (${fmtInt(s.count)})${s.in_coverage ? '' : ', zählt noch nicht mit'}`),
      ),
    ),
  );
}

// ------------------------------------------------------------------- gaps
/**
 * Populated 100 m cells without an AED in reach, in true size: white squares with an orange edge;
 * far out, where a cell has only a few pixels, solid orange. The census grid (EPSG:3035) is turned
 * against north by about (lon - 10°) * sin(lat); checked against pyproj, error below 0.2 m.
 */
class GapCells extends L.GridLayer {
  /** Per cell, in pixels at zoom 0: centre x and y, half an edge to the grid's east as x and y. */
  private readonly cells: Float64Array;

  constructor(cells: [number, number, number][]) {
    super({ pane: 'cells', updateWhenIdle: false });
    const rad = Math.PI / 180;
    this.cells = new Float64Array(cells.length * 4);
    cells.forEach(([lon, lat], i) => {
      const { x, y } = L.CRS.EPSG3857.latLngToPoint(L.latLng(lat, lon), 0);
      const half = 50 / (156543.03 * Math.cos(lat * rad));
      const turn = (lon - 10) * rad * Math.sin(((lat + 52) / 2) * rad);
      this.cells.set([x, y, Math.cos(turn) * half, Math.sin(turn) * half], i * 4);
    });
  }

  protected createTile({ x: tx, y: ty, z }: L.Coords): HTMLElement {
    const { x: size } = this.getTileSize();
    const tile = document.createElement('canvas');
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    tile.width = tile.height = size * ratio;
    const ctx = tile.getContext('2d')!;
    ctx.scale(ratio, ratio);
    const zoom = 2 ** z;
    const c = this.cells;
    for (let i = 0; i < c.length; i += 4) {
      const x = c[i] * zoom - tx * size;
      const y = c[i + 1] * zoom - ty * size;
      const edge = 2 * Math.hypot(c[i + 2], c[i + 3]) * zoom;
      if (x < -edge || y < -edge || x > size + edge || y > size + edge) continue;
      const line = Math.min(3, Math.max(1.2, edge * 0.1));
      // the drawn square leaves a small joint; tiny cells keep at least 2 pixels
      const f = edge < 4.5 ? Math.max(0.9, 2 / edge) : 0.94 - line / edge;
      const [a, b] = [c[i + 2] * zoom * f, c[i + 3] * zoom * f];
      ctx.moveTo(x - a - b, y - b + a);
      ctx.lineTo(x + a - b, y + b + a);
      ctx.lineTo(x + a + b, y + b - a);
      ctx.lineTo(x - a + b, y - b - a);
      ctx.closePath();
      ctx.lineWidth = line;
      ctx.fillStyle = edge < 4.5 ? ORANGE : 'rgba(255, 255, 255, 0.65)';
      ctx.strokeStyle = edge < 4.5 ? 'transparent' : ORANGE;
    }
    ctx.fill();
    ctx.stroke();
    return tile;
  }
}

async function refreshGaps(): Promise<void> {
  const token = ++gapsToken;
  layers.gaps.clearLayers();
  gapCount = null;
  renderGapsMsg();
  if (!state.layers.gaps || !state.data) return;
  try {
    const { cells } = await loadGaps(state.data.meta.region, state.scenario, state.radius);
    if (token !== gapsToken) return;
    layers.gaps.addLayer(new GapCells(cells));
    gapCount = cells.length;
    renderGapsMsg();
  } catch {
    if (token === gapsToken) $('gaps-msg').textContent = 'Für diese Einstellung gibt es keine Daten zu Lücken.';
  }
}

function renderGapsMsg(): void {
  const { level, id } = scope();
  const m = metricFor(level, id);
  $('gaps-msg').textContent =
    gapCount === null || !m
      ? ''
      : `Jedes Quadrat ist ein bewohntes Feld (100\u00a0×\u00a0100\u00a0m) ohne Defi in ${fmtMeters(state.radius)}. ${
          level === 'district' ? `Im Landkreis sind es ${fmtInt(gapCount)}, dort` : `In ${muniName(id)}`
        } wohnen ${fmtInt((m.population ?? 0) - (m.covered_population ?? 0))} Menschen${level === 'district' ? '' : ' in solchen Feldern'}.`;
}

// ------------------------------------------------------------ suggestions
function recPopup(r: Recommendation): HTMLElement {
  return h(
    'div',
    null,
    h('h3', null, `Vorschlag ${r.rank}: ${placeLabel(r.label)}`),
    h(
      'p',
      null,
      `Ein Defi hier würde ${fmtInt(r.added_population)} Menschen zusätzlich erreichen. ${state.selected ? 'In der Gemeinde' : 'Im Landkreis'} wären es ${r.rank === 1 ? 'dann' : 'zusammen mit den Vorschlägen davor'} ${fmtPct(r.cumulative_rate)}.`,
    ),
    h('p', { class: 'hint' }, 'Rechnerischer Vorschlag, keine Planung vor Ort.'),
  );
}

function refreshRecs(): void {
  layers.recs.clearLayers();
  $('recbox').hidden = !state.layers.recs;
  if (!state.layers.recs || !state.data) return;
  const items = recsInScope();
  const { level, id } = scope();
  const out = $('rec-out');
  $('k-row').hidden = level === 'municipality';
  if (!items.length) {
    out.replaceChildren(h('p', { class: 'hint' }, 'Für diese Auswahl gibt es keine Vorschläge.'));
    return;
  }
  const list = h('ol', { class: 'rec-list' });
  for (const r of items) {
    const name = `Vorschlag ${r.rank}: ${placeLabel(r.label)}`;
    const marker = L.marker([r.lat, r.lon], {
      icon: L.divIcon({ className: 'mark', html: recSign(r.rank), iconSize: [34, 34], popupAnchor: [0, -10] }),
      title: name,
      alt: name,
      zIndexOffset: 30000 - r.rank * 1000, // the first ones on top
    })
      .bindPopup(() => recPopup(r), { maxWidth: 290 })
      .addTo(layers.recs);
    const btn = h(
      'button',
      { type: 'button' },
      recSign(r.rank),
      h('span', null, placeLabel(r.label)),
      h('span', { class: 'rec-gain' }, `+ ${fmtInt(r.added_population)}`),
    );
    btn.addEventListener('click', () => {
      setSheet(false);
      map.setView([r.lat, r.lon], Math.max(map.getZoom(), 15));
      marker.openPopup();
    });
    list.append(h('li', null, btn));
  }
  const gain = items.reduce((sum, r) => sum + (r.added_population ?? 0), 0);
  const day = state.data.metrics.levels[level][id]?.radii[String(state.radius)]?.all;
  out.replaceChildren(
    h(
      'p',
      null,
      `${items.length === 1 ? 'Ein neuer Defi würde' : `${items.length} neue Defis würden`} ${fmtInt(gain)} Menschen zusätzlich erreichen: `,
      h('strong', null, `${fmtPct(items[items.length - 1].cumulative_rate)} statt ${fmtPct(day?.coverage_rate)}`),
      ` ${level === 'district' ? 'im Landkreis' : 'in der Gemeinde'}.`,
    ),
    list,
    h(
      'p',
      { class: 'hint' },
      'Zahl rechts: Menschen, die zusätzlich erreicht werden. Rechnerische Vorschläge, keine Planung vor Ort.',
      state.scenario !== 'all' && ' Berechnet für die Ansicht Tag.',
    ),
  );
}

// ---------------------------------------------------------------- results
function renderAnswer(): void {
  const { meta } = state.data!;
  const { level, id } = scope();
  const m = metricFor(level, id);
  $('title').textContent =
    level === 'municipality'
      ? `Wie gut ist ${muniName(id)} versorgt?`
      : `Wie gut ist ${/^(Landk|K)reis /.test(meta.name) ? 'der ' : ''}${meta.name} versorgt?`;
  $('btn-back').hidden = level === 'district';
  $('answer').replaceChildren(
    h(
      'p',
      { class: 'answer-main' },
      h('strong', { class: 'big' }, fmtPct(m?.coverage_rate)),
      h('span', null, `der Menschen wohnen höchstens ${fmtMeters(state.radius)} Fußweg von einem eingetragenen Defi entfernt.`),
    ),
    h(
      'p',
      { class: 'hint' },
      `${fmtInt(m?.covered_population)} von ${fmtInt(m?.population)} · Ansicht ${viewOf(state.scenario).label} · Stand ${fmtDate(meta.snapshot_date)}`,
    ),
  );
}

/** Shares as strips: blue = reached, white with orange edge = gap. */
function bars(caption: string, rows: { label: string; rate: number | null | undefined; on?: boolean }[]): HTMLElement {
  return h(
    'div',
    { class: 'bars' },
    h('h3', null, caption),
    h(
      'ul',
      null,
      ...rows.map((r) =>
        h(
          'li',
          r.on ? { class: 'on' } : null,
          h('span', null, r.label),
          h('span', { class: 'bar', 'aria-hidden': 'true' }, h('span', { style: `width:${(r.rate ?? 0) * 100}%` })),
          h('span', { class: 'bar-value' }, fmtPct(r.rate)),
        ),
      ),
    ),
  );
}

function renderFacts(): void {
  const data = state.data!;
  const { level, id } = scope();
  const m = metricFor(level, id);
  if (!m) {
    $('facts').replaceChildren(h('p', null, 'Für diese Auswahl gibt es keine Zahlen.'));
    return;
  }
  const isMuni = level === 'municipality';
  const munis = data.municipalities.features.map((f) => f.properties);
  const tied = munis.filter((p) => metricFor('municipality', p.ags)?.rank === m.rank).length - 1;
  const vgId = munis.find((p) => p.ags === id)?.vg_ars;
  const vg = isMuni && vgId ? metricFor('vg', vgId) : undefined;
  $('facts').replaceChildren(
    bars(
      'Anteil nach Entfernung',
      data.meta.radii_m.map((r) => ({
        label: `${fmtMeters(r)}`,
        rate: metricFor(level, id, r)?.coverage_rate,
        on: r === state.radius,
      })),
    ),
    ...(isMuni
      ? [
          bars(`Vergleich bei ${fmtMeters(state.radius)}`, [
            { label: muniName(id), rate: m.coverage_rate, on: true },
            // Municipalities without a Verbandsgemeinde are their own unit; no second line for them.
            ...(vg && vg.population !== m.population
              ? [{ label: `VG ${data.metrics.levels.vg[vgId!].name}`, rate: vg.coverage_rate }]
              : []),
            { label: 'Landkreis', rate: metricFor('district', data.meta.district_id)?.coverage_rate },
          ]),
        ]
      : []),
    kv([
      ['Platz im Landkreis', isMuni && m.rank ? `${m.rank} von ${m.rank_of}${tied ? `, geteilt mit ${tied} weiteren` : ''}` : null],
      ['Typischer Weg zum Defi (Median)', fmtMeters(m.median_distance_m)],
      ['Durchschnittlicher Weg', fmtMeters(m.mean_distance_m)],
      [state.scenario === 'all' ? 'Eingetragene Defis' : 'Defis, die mitzählen', fmtInt(m.aeds_in_area)],
      ['davon Zeiten unbekannt', m.share_access_unknown !== null && fmtPct(m.share_access_unknown)],
      ['davon Angaben unvollständig', m.share_aeds_missing_info !== null && fmtPct(m.share_aeds_missing_info)],
      ['Defis je 10.000 Menschen', fmtDec(m.aeds_per_10k)],
    ]),
    h(
      'p',
      { class: 'hint' },
      m.aeds_in_area
        ? `Median: Die Hälfte der Menschen hat es weiter. Weg = Luftlinie × ${fmtDec(data.meta.detour_factor)}. Angaben unvollständig: Zugang oder Zeiten fehlen im Eintrag.`
        : `Hier ist kein Defi eingetragen${state.scenario === 'all' ? '' : ', der in dieser Ansicht zählt'}. Das heißt nicht, dass es keinen gibt.`,
    ),
  );
}

function renderTable(): void {
  const rows = state
    .data!.municipalities.features.map((f) => ({ p: f.properties, m: metricFor('municipality', f.properties.ags) }))
    .sort((a, b) => (b.m?.coverage_rate ?? -1) - (a.m?.coverage_rate ?? -1) || a.p.name.localeCompare(b.p.name, 'de'));
  document.querySelector('#muni-table tbody')!.replaceChildren(
    ...rows.map(({ p, m }) => {
      const btn = h('button', { type: 'button', class: 'link' }, p.name);
      btn.addEventListener('click', () => select(p.ags));
      return h(
        'tr',
        p.ags === state.selected ? { class: 'on' } : null,
        h('td', null, m?.rank ? String(m.rank) : '–'),
        h('th', { scope: 'row' }, btn),
        h('td', null, h('span', { class: 'swatch', style: `background:${colorFor(m?.coverage_rate)}` }), fmtPct(m?.coverage_rate)),
        h('td', null, fmtInt(m?.population)),
      );
    }),
  );
}

/** `zoom` is off for clicks on the map: there the user already sees the place. */
function select(ags: string | null, zoom = true): void {
  state.selected = ags;
  outline.clearLayers();
  const feature = state.data?.municipalities.features.find((f) => f.properties.ags === ags);
  if (feature) {
    const line = (color: string, weight: number) =>
      L.geoJSON(feature, { pane: 'outline', interactive: false, style: { fill: false, color, weight } }).addTo(outline);
    line(WHITE, 6);
    line(NAVY, 3);
  }
  $<HTMLInputElement>('inp-search').value = ags ? muniName(ags) : '';
  setSheet(false);
  refresh();
  if (!zoom) return;
  $('panel-scroll').scrollTop = 0; // chosen in the panel: show (and read out) the answer
  $('title').focus({ preventScroll: true });
  fit(feature ? L.geoJSON(feature).getBounds() : null);
}

/** Shows the bounds, or the whole district. Heading and answer decide how much room the map has. */
function fit(bounds: L.LatLngBounds | null): void {
  placeMap();
  const [w, s, e, n] = state.data!.meta.bbox;
  if (bounds) map.fitBounds(bounds, { padding: [24, 24], maxZoom: 14 });
  else map.fitBounds([[s, w], [n, e]], { paddingTopLeft: [8, 8], paddingBottomRight: [8, 24] });
}

/** Everything that depends on distance, view or selection. */
function refresh(): void {
  if (!state.data) return;
  $('scenario-note').textContent =
    viewOf(state.scenario).note + (state.scenario === 'all' ? '' : ' Die anderen sind auf der Karte blass.');
  renderAnswer();
  renderFacts();
  renderTable();
  refreshAreas();
  refreshAeds();
  refreshRecs();
  renderGapsMsg();
}

// ----------------------------------------------------------------- search
const norm = (s: string): string => s.toLocaleLowerCase('de').normalize('NFD').replace(/\p{Diacritic}/gu, '');

/** Combobox: the list opens on typing, clicking or arrow keys; the focus stays in the field. */
function setupSearch(): void {
  const input = $<HTMLInputElement>('inp-search');
  const list = $('search-results');
  let active = -1;

  const items = () => [...list.querySelectorAll<HTMLElement>('[data-ags]')];
  const close = () => {
    list.hidden = true;
    input.setAttribute('aria-expanded', 'false');
    input.removeAttribute('aria-activedescendant');
  };
  const mark = (i: number) => {
    const all = items();
    active = all.length ? (i + all.length) % all.length : -1;
    all.forEach((el, n) => el.setAttribute('aria-selected', String(n === active)));
    all[active]?.scrollIntoView({ block: 'nearest' });
    if (all[active]) input.setAttribute('aria-activedescendant', all[active].id);
  };
  const open = (query: string) => {
    const q = norm(query.trim());
    const data = state.data;
    if (!data) return;
    const hits = data.municipalities.features
      .map((f) => f.properties)
      .filter((p) => norm(p.name).includes(q))
      .sort((a, b) => Number(norm(b.name).startsWith(q)) - Number(norm(a.name).startsWith(q)) || a.name.localeCompare(b.name, 'de'));
    list.replaceChildren(
      ...hits.map((p) => {
        const vg = p.vg_ars ? data.metrics.levels.vg[p.vg_ars]?.name : null;
        return h(
          'li',
          { role: 'option', id: `opt-${p.ags}`, 'data-ags': p.ags, 'aria-selected': 'false' },
          p.name,
          vg && vg !== p.name && h('span', { class: 'hint' }, ` VG ${vg}`),
        );
      }),
      ...(hits.length ? [] : [h('li', { class: 'none', role: 'option', 'aria-disabled': 'true' }, 'Keine Gemeinde gefunden')]),
    );
    list.hidden = false;
    list.scrollTop = 0;
    input.setAttribute('aria-expanded', 'true');
    input.removeAttribute('aria-activedescendant');
    active = -1;
  };
  const choose = (el: HTMLElement | null | undefined) => {
    if (!el?.dataset.ags) return;
    close();
    input.blur();
    select(el.dataset.ags);
  };

  input.addEventListener('input', () => open(input.value));
  input.addEventListener('click', () => {
    input.select();
    if (list.hidden) open('');
  });
  input.addEventListener('blur', () => {
    close();
    input.value = state.selected ? muniName(state.selected) : '';
  });
  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      if (list.hidden) open('');
      mark(active + (e.key === 'ArrowDown' ? 1 : active < 0 ? 0 : -1));
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (!list.hidden) choose(items()[Math.max(active, 0)]);
    } else if (e.key === 'Escape') close();
  });
  list.addEventListener('mousedown', (e) => e.preventDefault()); // keep the focus in the field
  list.addEventListener('click', (e) => choose((e.target as HTMLElement).closest<HTMLElement>('[data-ags]')));
}

// ------------------------------------------------------ layout and controls
/** The sheet exists only on phones (style.css shows its button there). */
const isSheet = (): boolean => getComputedStyle($('sheet-toggle')).display !== 'none';
const sheetOpen = (): boolean => $('panel').classList.contains('open');

function setSheet(open: boolean): void {
  $('panel').classList.toggle('open', open);
  $('sheet-toggle').setAttribute('aria-expanded', String(open));
  $('sheet-toggle').textContent = open ? 'Karte zeigen' : 'Suche, Einstellungen, Details';
  if (!open && isSheet()) $('panel-scroll').scrollTop = 0;
}

/** The map ends where the closed sheet begins, so nothing on it is covered. */
function placeMap(): void {
  if (!sheetOpen()) $('main').style.setProperty('--peek', `${$('panel').offsetHeight}px`);
  map.invalidateSize();
}

function setupLayout(): void {
  $('sheet-toggle').addEventListener('click', () => setSheet(!sheetOpen()));
  const observer = new ResizeObserver(placeMap);
  observer.observe($('panel'));
  observer.observe($('map'));
}

/** Row of radio buttons that look like one switch. */
function segments(box: HTMLElement, name: string, options: [string, string][], value: string, onChange: (v: string) => void): void {
  box.replaceChildren(
    ...options.map(([v, label]) => {
      const input = h('input', { type: 'radio', name, value: v });
      input.checked = v === value;
      input.addEventListener('change', () => onChange(v));
      return h('label', null, input, h('span', null, label));
    }),
  );
}

function fillControls(data: RegionData): void {
  const { meta } = data;
  if (!meta.radii_m.includes(state.radius)) state.radius = meta.radii_m[0];
  if (!meta.scenarios.includes(state.scenario)) state.scenario = meta.scenarios[0];
  if (!meta.variants.includes(state.variant)) state.variant = meta.variants[0];
  const sel = $<HTMLSelectElement>('sel-radius');
  sel.replaceChildren(...meta.radii_m.map((r) => h('option', { value: String(r) }, `${fmtMeters(r)} Fußweg`)));
  sel.value = String(state.radius);
  segments($('seg-scenario'), 'scenario', meta.scenarios.map((s) => [s, viewOf(s).label]), state.scenario, (s) => {
    state.scenario = s;
    refresh();
    void refreshGaps();
  });
  const variants: Record<string, string> = { A: 'überall im Ort', B: 'öffentliche Orte' };
  segments($('seg-variant'), 'variant', meta.variants.map((v) => [v, variants[v] ?? v]), state.variant, (v) => {
    state.variant = v;
    refreshRecs();
  });
  $<HTMLInputElement>('rng-k').max = String(meta.k_max_district || 20);
  renderAedKey(data);
  $('sources').replaceChildren(
    'Daten: ',
    extLink('https://www.openstreetmap.org/copyright', '© OpenStreetMap-Mitwirkende'),
    ` (ODbL), Stand ${fmtDate(meta.snapshot_date)}`,
    ...(meta.external_sources ?? []).map((s) => {
      const url = safeHttpUrl(s.url);
      return h('span', null, ' · ', url ? extLink(url, s.name) : s.name, `, abgerufen ${fmtDate(s.retrieved_date)}`);
    }),
    ...meta.attributions.filter((a) => !a.includes('OpenStreetMap')).map((a) => ` · ${a}`),
  );
}

function bindControls(): void {
  $('btn-back').addEventListener('click', () => select(null));
  $('sel-radius').addEventListener('change', (e) => {
    state.radius = Number((e.target as HTMLSelectElement).value);
    refresh();
    void refreshGaps();
  });
  for (const key of ['aeds', 'gaps', 'recs'] as const) {
    $<HTMLInputElement>(`chk-${key}`).addEventListener('change', (e) => {
      state.layers[key] = (e.target as HTMLInputElement).checked;
      showLayers();
      if (key === 'gaps') void refreshGaps();
      refreshAreas();
      refreshRecs();
    });
  }
  $('rng-k').addEventListener('input', (e) => {
    state.k = Number((e.target as HTMLInputElement).value);
    $('out-k').textContent = String(state.k);
    refreshRecs();
  });
  setupSearch();
  setupLayout();
  // Registered before setupNearby: isPicking() is still true when this handler runs.
  map.on('click', () => {
    if (nearby?.isPicking() && isSheet()) {
      setSheet(true);
      setTimeout(() => $('h-near').scrollIntoView({ block: 'start' }));
    }
  });
  nearby = setupNearby({
    map,
    getAeds: () => aeds,
    getDetour: () => state.data?.meta.detour_factor ?? 1.3,
    getSnapshot: () => state.data?.meta.snapshot_date,
  });
  // These buttons lead to the map, so the sheet has to make room.
  $('btn-near-pick').addEventListener('click', () => {
    if (nearby?.isPicking()) setSheet(false);
  });
  $('near-out').addEventListener('click', (e) => {
    if ((e.target as HTMLElement).closest('button')) setSheet(false);
  });
}

function showLayers(): void {
  for (const key of ['aeds', 'gaps', 'recs'] as const) {
    if (state.layers[key]) layers[key].addTo(map);
    else layers[key].remove();
  }
}

// ------------------------------------------------------------------ start
function showError(message: string): void {
  const el = $('data-error');
  el.hidden = false;
  el.textContent = `${message} Die Dateien erzeugt die Pipeline, sie liegen unter web/public/data/ (siehe README).`;
  $('answer').replaceChildren();
}

async function openRegion(key: string): Promise<void> {
  try {
    const data = await loadRegion(key);
    state.data = data;
    state.selected = null;
    outline.clearLayers();
    $('data-error').hidden = true;
    fillControls(data);
    buildAreas(data);
    buildAeds(data);
    showLayers();
    refresh();
    fit(null);
    onZoom();
    void refreshGaps();
    const zoom = map.getZoom();
    void document.fonts.ready.then(() => {
      // the final fonts change the height of the sheet and with it the room for the map
      if (map.getZoom() === zoom && !state.selected) fit(null);
    });
  } catch (err) {
    state.data = null;
    showError(err instanceof DataError ? `Für „${key}“ fehlen Daten.` : 'Die Daten konnten nicht gelesen werden.');
    console.error(err);
  }
}

async function init(): Promise<void> {
  bindControls();
  const regions = await loadRegions().catch(() => []);
  if (!regions.length) return showError('Es wurden keine Daten gefunden.');
  const sel = $<HTMLSelectElement>('sel-region');
  sel.replaceChildren(...regions.map((r) => h('option', { value: r.key }, r.name)));
  $('region-row').hidden = regions.length < 2;
  sel.addEventListener('change', () => void openRegion(sel.value));
  await openRegion(regions[0].key);
}

void init();
