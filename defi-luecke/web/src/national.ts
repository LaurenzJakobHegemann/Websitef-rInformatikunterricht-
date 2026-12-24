// Defi-Lücke Deutschland: nationwide view of AED coverage (data from pipeline/national.py).
// Levels: states → districts (zoomed out) → municipalities + 1 km distance grid (zoomed in).
// Not an emergency tool: data are incomplete; in an emergency call 112 first.
import 'leaflet/dist/leaflet.css';
import './national.css';
import L from 'leaflet';

import { DATA_BASE, TILE_ATTRIBUTION, TILE_MAX_ZOOM, TILE_URL } from './config';
import { haversineM } from './nearby';

// ---------------------------------------------------------------- types

type Scenario = 'all' | 'night_strict' | 'night_optimistic' | 'all_sources';
interface AreaProps {
  ags: string;
  name: string;
  type: string;
  ewz: number;
  pop: number;
  cov: Record<string, (number | null)[]>;
  med: Record<string, number | null>;
  aeds: Record<string, number>;
  per10k: number | null;
  recs?: Rec[];
}
interface Rec {
  rank: number;
  lon: number;
  lat: number;
  label: string;
  added: number;
  rate: number;
}
interface SourceInfo {
  key: string;
  name: string;
  kind: string;
  snapshot: string | null;
  n_raw: number;
  n_after_dedupe: number;
  n_already_known: number;
  license: string | null;
  attribution: string | null;
  url: string | null;
  area: string | null;
  count_in_coverage: boolean;
  error: string | null;
  index: number;
  in_germany: number;
}
interface Meta {
  generated_at: string;
  radii_m: number[];
  scenarios: Scenario[];
  grid_scenarios: Scenario[];
  detour_factor: number;
  census_date: string;
  boundaries: string;
  census_attribution: string;
  recommendation: { radius_m: number; k: number; scenario: string };
  totals: AreaProps & { cells: number };
  laender: { ags: string; name: string }[];
  sources: SourceInfo[];
}
type AedRow = [number, number, number, number, number, string | null, string | null, string | null, string | null, string | null, string | null];
interface Grid {
  scale: number;
  size_m: number;
  lon: number[];
  lat: number[];
  pop: number[];
  [scenario: string]: number[] | number | string[];
}
type Geo = GeoJSON.FeatureCollection<GeoJSON.Polygon | GeoJSON.MultiPolygon, AreaProps>;

// ---------------------------------------------------------------- labels

const SCENARIO_LABEL: Record<Scenario, string> = {
  all: 'Tag: alle öffentlichen Defis (OpenStreetMap)',
  night_strict: 'Nacht: nur rund um die Uhr zugänglich',
  night_optimistic: 'Nacht, optimistisch: 24/7 + draußen ohne Zeitangabe',
  all_sources: 'Alle Quellen: OSM + amtliche Listen',
};
const SCENARIO_SHORT: Record<Scenario, string> = {
  all: 'Tag',
  night_strict: 'Nacht',
  night_optimistic: 'Nacht (optimistisch)',
  all_sources: 'alle Quellen',
};
const AVAIL = ['Zugang/Zeiten unbekannt', 'eingeschränkte Zeiten', 'rund um die Uhr (24/7)'];
const AVAIL_COLOR = ['#7a7a7a', '#e08a00', '#0b7a3e'];
const COV_COLORS = ['#a50026', '#f46d43', '#fee08b', '#a6d96a', '#1a9850'];
const DIST_BREAKS = [150, 300, 500, 1000, 2000];
const DIST_COLORS = ['#1a9850', '#a6d96a', '#fee08b', '#f46d43', '#d73027', '#7f0000'];
const WALK_M_PER_MIN = 1.4 * 60;
const DETAIL_ZOOM = 9;
const AED_ZOOM = 9;

// ---------------------------------------------------------------- helpers

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const nf = new Intl.NumberFormat('de-DE');
const fmtInt = (v: number | null | undefined) => (v == null ? '–' : nf.format(Math.round(v)));
const fmtPct = (v: number | null | undefined, d = 1) =>
  v == null ? '–' : `${(v * 100).toFixed(d).replace('.', ',')} %`;
const fmtM = (m: number | null | undefined) =>
  m == null
    ? '–'
    : m < 1000
      ? `${nf.format(Math.round(m / 10) * 10)} m`
      : `${(m / 1000).toFixed(1).replace('.', ',')} km`;
const esc = (s: unknown) =>
  String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!);
function safeUrl(u: string | null | undefined): string | null {
  if (!u) return null;
  try {
    const p = new URL(u);
    return p.protocol === 'https:' || p.protocol === 'http:' ? p.href : null;
  } catch {
    return null;
  }
}
async function getJson<T>(path: string): Promise<T> {
  const r = await fetch(DATA_BASE + 'de/' + path);
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return (await r.json()) as T;
}

function ringContains(ring: number[][], x: number, y: number): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}
function polyContains(g: GeoJSON.Polygon | GeoJSON.MultiPolygon, x: number, y: number): boolean {
  const polys = g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
  return polys.some((rings) => ringContains(rings[0], x, y) && !rings.slice(1).some((h) => ringContains(h, x, y)));
}
function findArea(geo: Geo | undefined, lat: number, lon: number) {
  return geo?.features.find((f) => polyContains(f.geometry, lon, lat));
}

// ---------------------------------------------------------------- state

const state = {
  radiusIdx: 2,
  scenario: 'all' as Scenario,
  selected: null as AreaProps | null,
  selectedLevel: '' as '' | 'land' | 'kreis' | 'gemeinde',
};
let meta: Meta;
let laender: Geo;
let kreise: Geo;
let aedRows: AedRow[] = [];
const gemeinden = new Map<string, Geo>();
const grids = new Map<string, Grid>();
const landBounds = new Map<string, L.LatLngBounds>();

// ---------------------------------------------------------------- map

const map = L.map('map', { preferCanvas: true, zoomControl: true, minZoom: 5, maxZoom: TILE_MAX_ZOOM }).setView(
  [51.1, 10.4],
  6,
);
const tiles = L.tileLayer(TILE_URL, { attribution: TILE_ATTRIBUTION, maxZoom: TILE_MAX_ZOOM }).addTo(map);
// Some hosts (e.g. sandboxed previews) block the basemap: say so instead of a silent grey map.
tiles.once('tileerror', () => {
  const note = L.DomUtil.create('div', 'de-tilenote');
  note.textContent = 'Ohne Hintergrundkarte (hier gesperrt)';
  map.getContainer().appendChild(note);
});
map.attributionControl.addAttribution('Defis: © OpenStreetMap-Mitwirkende (ODbL) + amtliche Quellen · Zensus 2022 © Destatis · VG250 © GeoBasis-DE/BKG');
const canvas = L.canvas({ padding: 0.3 });
map.createPane('grid').style.zIndex = '350';
map.createPane('areas').style.zIndex = '400';
map.createPane('points').style.zIndex = '600';
const gridRenderer = L.canvas({ pane: 'grid', padding: 0.2 });
const pointRenderer = L.canvas({ pane: 'points', padding: 0.3 });

let kreisLayer: L.GeoJSON | null = null;
let landLayer: L.GeoJSON | null = null;
const gemLayer = L.layerGroup().addTo(map);
const gridLayer = L.layerGroup();
const aedLayer = L.layerGroup();
const recLayer = L.layerGroup().addTo(map);
const youLayer = L.layerGroup().addTo(map);
const gemLayers = new Map<string, L.GeoJSON>();

function rateOf(p: AreaProps): number | null {
  return p.cov[state.scenario]?.[state.radiusIdx] ?? null;
}
let breaks: number[] = [];
function computeBreaks() {
  const rates = kreise.features.map((f) => rateOf(f.properties)).filter((r): r is number => r != null);
  const sorted = [...rates].sort((a, b) => a - b);
  const q = (p: number) => sorted[Math.min(sorted.length - 1, Math.floor(p * sorted.length))] ?? 0;
  // quintiles of the districts, so every colour is used at the current setting
  breaks = [q(0.2), q(0.4), q(0.6), q(0.8)];
}
function covColor(r: number | null): string {
  if (r == null) return '#bdbdbd';
  const i = breaks.findIndex((b) => r <= b);
  return COV_COLORS[i === -1 ? COV_COLORS.length - 1 : i];
}
function distColor(d: number): string {
  if (d < 0) return '#4d0000';
  const i = DIST_BREAKS.findIndex((b) => d <= b);
  return DIST_COLORS[i === -1 ? DIST_COLORS.length - 1 : i];
}

function areaStyle(f?: GeoJSON.Feature<GeoJSON.Geometry, AreaProps>): L.PathOptions {
  const p = f!.properties;
  const sel = state.selected?.ags === p.ags;
  return {
    pane: 'areas',
    renderer: canvas,
    weight: sel ? 3 : 0.6,
    color: sel ? '#111' : '#ffffff',
    fillColor: covColor(rateOf(p)),
    fillOpacity: map.hasLayer(gridLayer) ? 0.08 : map.getZoom() >= 13 ? 0.18 : map.getZoom() >= 11 ? 0.4 : 0.62,
  };
}

function bindArea(level: 'kreis' | 'gemeinde') {
  return (f: GeoJSON.Feature<GeoJSON.Geometry, AreaProps>, layer: L.Layer) => {
    const p = f.properties;
    layer.on('click', (e: L.LeafletMouseEvent) => {
      L.DomEvent.stopPropagation(e);
      select(p, level);
    });
    (layer as L.Path).bindTooltip(() => `<b>${esc(p.name)}</b><br>${fmtPct(rateOf(p))} erreichbar`, {
      sticky: true,
      direction: 'top',
    });
  };
}

function restyle() {
  computeBreaks();
  kreisLayer?.setStyle(areaStyle as L.StyleFunction);
  gemLayers.forEach((l) => l.setStyle(areaStyle as L.StyleFunction));
  renderLegend();
  if (map.hasLayer(gridLayer)) drawGrid();
  if (state.selected) renderSelected();
  else renderOverview();
}

// ---------------------------------------------------------------- lazy layers

function visibleLaender(): string[] {
  const b = map.getBounds();
  return [...landBounds].filter(([, lb]) => lb.intersects(b)).map(([a]) => a);
}

async function ensureGemeinden(land: string): Promise<Geo> {
  let g = gemeinden.get(land);
  if (!g) {
    g = await getJson<Geo>(`gemeinden/${land}.geojson`);
    gemeinden.set(land, g);
  }
  return g;
}
async function ensureGrid(land: string): Promise<Grid> {
  let g = grids.get(land);
  if (!g) {
    g = await getJson<Grid>(`grid/${land}.json`);
    grids.set(land, g);
  }
  return g;
}

async function updateDetail() {
  const z = map.getZoom();
  const detail = z >= DETAIL_ZOOM;
  if (kreisLayer) {
    if (detail && map.hasLayer(kreisLayer)) map.removeLayer(kreisLayer);
    if (!detail && !map.hasLayer(kreisLayer)) kreisLayer.addTo(map);
  }
  if (!detail) {
    gemLayer.clearLayers();
  } else {
    for (const land of visibleLaender()) {
      if (!gemLayers.has(land)) {
        const geo = await ensureGemeinden(land);
        gemLayers.set(
          land,
          L.geoJSON(geo, { style: areaStyle as L.StyleFunction, onEachFeature: bindArea('gemeinde') }),
        );
      }
      const l = gemLayers.get(land)!;
      if (!gemLayer.hasLayer(l)) gemLayer.addLayer(l);
    }
  }
  const showAeds = ($('chk-aed') as HTMLInputElement).checked && z >= AED_ZOOM;
  if (showAeds && !map.hasLayer(aedLayer)) aedLayer.addTo(map);
  if (!showAeds && map.hasLayer(aedLayer)) map.removeLayer(aedLayer);
  if (map.hasLayer(gridLayer)) drawGrid();
}

let gridToken = 0;
async function drawGrid() {
  const token = ++gridToken;
  const scen = meta.grid_scenarios.includes(state.scenario) ? state.scenario : 'all';
  const lands = map.getZoom() >= 7 ? visibleLaender() : meta.laender.map((l) => l.ags);
  const loaded = await Promise.all(lands.map(ensureGrid));
  if (token !== gridToken) return;
  gridLayer.clearLayers();
  const b = map.getBounds().pad(0.2);
  for (const g of loaded) {
    const d = g[scen] as number[];
    for (let i = 0; i < g.lon.length; i++) {
      const lat = g.lat[i] * g.scale;
      const lon = g.lon[i] * g.scale;
      if (!b.contains([lat, lon])) continue;
      const dLat = 500 / 111320;
      const dLon = 500 / (111320 * Math.cos((lat * Math.PI) / 180));
      L.rectangle(
        [
          [lat - dLat, lon - dLon],
          [lat + dLat, lon + dLon],
        ],
        { renderer: gridRenderer, stroke: false, fillColor: distColor(d[i]), fillOpacity: 0.72, interactive: false },
      ).addTo(gridLayer);
    }
  }
}

function buildAeds() {
  aedLayer.clearLayers();
  const bit = ['all', 'night_strict', 'night_optimistic', 'all_sources'].indexOf(state.scenario);
  for (const r of aedRows) {
    const [lon, lat, src, flags, avail] = r;
    const counts = (flags >> bit) & 1;
    const shown = (flags >> 3) & 1; // all public sites
    if (!shown && !counts) continue;
    const official = meta.sources[src]?.kind !== 'osm';
    const m = L.circleMarker([lat, lon], {
      renderer: pointRenderer,
      pane: 'points',
      radius: official ? 6 : 5,
      color: official ? '#5b2a86' : '#ffffff',
      weight: official ? 2.5 : 1.2,
      fillColor: AVAIL_COLOR[avail],
      fillOpacity: counts ? 0.95 : 0.35,
    });
    m.bindPopup(() => aedPopup(r, !!counts));
    aedLayer.addLayer(m);
  }
}

function aedPopup(r: AedRow, counts: boolean): string {
  const [, , src, , avail, location, oh, access, id, operator, indoor] = r;
  const s = meta.sources[src];
  const osm = s?.kind === 'osm' && id ? `https://www.openstreetmap.org/${id}` : null;
  const srcUrl = safeUrl(s?.url);
  return `<div class="de-pop">
    <b>${esc(location || 'Defibrillator')}</b>
    <div class="de-pop-av" style="--c:${AVAIL_COLOR[avail]}">${AVAIL[avail]}</div>
    ${oh ? `<div>Öffnungszeiten: ${esc(oh)}</div>` : ''}
    ${access ? `<div>Zugang: ${esc(access)}</div>` : ''}
    ${indoor ? `<div>Innen: ${esc(indoor === 'yes' ? 'ja' : indoor === 'no' ? 'nein (draußen)' : indoor)}</div>` : ''}
    ${operator ? `<div>Betreiber: ${esc(operator)}</div>` : ''}
    <div class="de-pop-src">Quelle: ${srcUrl ? `<a href="${esc(srcUrl)}" target="_blank" rel="noopener noreferrer">${esc(s?.name)}</a>` : esc(s?.name)}
    ${osm ? ` · <a href="${esc(osm)}" target="_blank" rel="noopener noreferrer">in OSM ansehen/bearbeiten</a>` : ''}</div>
    ${counts ? '' : `<div class="de-pop-note">Zählt im Szenario „${SCENARIO_SHORT[state.scenario]}“ nicht.</div>`}
  </div>`;
}

function buildRecs() {
  recLayer.clearLayers();
  if (!($('chk-rec') as HTMLInputElement).checked) return;
  const p = state.selected;
  if (!p) return;
  const kreis = state.selectedLevel === 'kreis' ? p : kreise.features.find((f) => f.properties.ags === p.ags.slice(0, 5))?.properties;
  for (const r of kreis?.recs ?? []) {
    L.marker([r.lat, r.lon], {
      pane: 'points',
      icon: L.divIcon({ className: 'de-rec', html: `<span>${r.rank}</span>`, iconSize: [26, 26] }),
      title: `Vorschlag ${r.rank}`,
    })
      .bindPopup(
        `<b>Vorschlag ${r.rank}: ${esc(r.label)}</b><br>+${fmtInt(r.added)} Menschen in ${meta.recommendation.radius_m} m erreichbar<br>Kreis danach: ${fmtPct(r.rate)}<br><small>Rechnerischer Vorschlag (Rasterzelle), kein geprüfter Standort.</small>`,
      )
      .addTo(recLayer);
  }
}

// ---------------------------------------------------------------- panel

function metricsTable(p: AreaProps): string {
  const rows = meta.radii_m
    .map(
      (r, i) =>
        `<tr${i === state.radiusIdx ? ' class="cur"' : ''}><th>${r} m</th>${(['all', 'night_strict', 'all_sources'] as Scenario[])
          .map((s) => `<td>${fmtPct(p.cov[s]?.[i])}</td>`)
          .join('')}</tr>`,
    )
    .join('');
  return `<table class="de-table"><thead><tr><th>Fußweg</th><th>Tag</th><th>Nacht</th><th>alle Quellen</th></tr></thead><tbody>${rows}</tbody></table>`;
}

function kpis(p: AreaProps): string {
  const r = meta.radii_m[state.radiusIdx];
  return `<div class="de-kpis">
    <div class="de-kpi"><span class="v">${fmtPct(rateOf(p))}</span><span class="l">erreichen in ${r} m einen Defi (${SCENARIO_SHORT[state.scenario]})</span></div>
    <div class="de-kpi"><span class="v">${fmtM(p.med[state.scenario])}</span><span class="l">Weg für die Hälfte der Menschen (Median)</span></div>
    <div class="de-kpi"><span class="v">${fmtInt(p.aeds[state.scenario])}</span><span class="l">Defis im Gebiet (${p.per10k == null ? '–' : p.per10k.toFixed(1).replace('.', ',')} je 10.000 Einw.)</span></div>
    <div class="de-kpi"><span class="v">${fmtInt(p.pop)}</span><span class="l">Einwohner (Zensus 2022)</span></div>
  </div>`;
}

function renderOverview() {
  const t = meta.totals;
  const ranking = laender.features
    .map((f) => f.properties)
    .sort((a, b) => (rateOf(b) ?? 0) - (rateOf(a) ?? 0))
    .map(
      (p, i) =>
        `<li><button type="button" data-land="${esc(p.ags)}"><span class="rk">${i + 1}</span><span class="nm">${esc(p.name)}</span><span class="bar" style="--w:${Math.round((rateOf(p) ?? 0) * 100 / Math.max(0.01, rateOf(t) ?? 0.01) * 50)}%"></span><span class="pc">${fmtPct(rateOf(p))}</span></button></li>`,
    )
    .join('');
  $('info').innerHTML = `
    <h2>Deutschland</h2>
    ${kpis(t)}
    <p class="de-hint">Tippe auf einen Kreis oder zoome hinein, um Gemeinden, Defis und das Entfernungsraster zu sehen. Mit „Mein Standort“ springt die Karte zu dir.</p>
    <h3>Bundesländer</h3>
    <ol class="de-rank">${ranking}</ol>`;
  $('info')
    .querySelectorAll<HTMLButtonElement>('button[data-land]')
    .forEach((b) =>
      b.addEventListener('click', () => {
        const p = laender.features.find((f) => f.properties.ags === b.dataset.land)!.properties;
        select(p, 'land');
      }),
    );
}

function renderSelected(extra = '') {
  const p = state.selected!;
  const lvl = { land: 'Bundesland', kreis: p.type, gemeinde: p.type, '': '' }[state.selectedLevel];
  const parent =
    state.selectedLevel === 'gemeinde'
      ? kreise.features.find((f) => f.properties.ags === p.ags.slice(0, 5))?.properties
      : null;
  const recs = state.selectedLevel === 'kreis' && p.recs?.length
    ? `<h3>Wo ein neuer Defi am meisten bringt</h3><ol class="de-recs">${p.recs
        .slice(0, 5)
        .map((r) => `<li><b>${esc(r.label)}</b>: +${fmtInt(r.added)} Menschen (Kreis danach ${fmtPct(r.rate)})</li>`)
        .join('')}</ol><p class="de-hint">Greedy-Optimierung für ${meta.recommendation.radius_m} m, Szenario Tag. Rasterzellen, keine geprüften Gebäude.</p>`
    : '';
  $('info').innerHTML = `
    <button type="button" class="de-back" id="btn-back">← Deutschland</button>
    ${extra}
    <h2>${esc(p.name)} <small>${esc(lvl)}</small></h2>
    ${parent ? `<p class="de-hint">im ${esc(parent.type)} <button type="button" class="de-link" id="btn-parent">${esc(parent.name)}</button> (${fmtPct(rateOf(parent))})</p>` : ''}
    ${kpis(p)}
    <h3>Anteil der Menschen mit Defi in Reichweite</h3>
    ${metricsTable(p)}
    ${recs}`;
  $('btn-back').addEventListener('click', () => {
    state.selected = null;
    state.selectedLevel = '';
    youLayer.clearLayers();
    restyle();
    buildRecs();
    map.flyToBounds(L.geoJSON(laender).getBounds(), { paddingBottomRight: [10, coveredBottom()] });
  });
  if (parent) $('btn-parent').addEventListener('click', () => select(parent, 'kreis'));
  $('info').querySelectorAll<HTMLButtonElement>('[data-goto]').forEach((b) =>
    b.addEventListener('click', () => map.flyTo([+b.dataset.lat!, +b.dataset.lon!], 17)),
  );
}

function select(p: AreaProps, level: 'land' | 'kreis' | 'gemeinde', fly = true) {
  if (near.active) closeNear();
  state.selected = p;
  state.selectedLevel = level;
  restyle();
  buildRecs();
  openPanel();
  if (fly) {
    const geo = level === 'land' ? laender : level === 'kreis' ? kreise : gemeinden.get(p.ags.slice(0, 2));
    const f = geo?.features.find((x) => x.properties.ags === p.ags);
    if (f)
      map.flyToBounds(L.geoJSON(f).getBounds(), {
        paddingTopLeft: [30, 30],
        paddingBottomRight: [30, coveredBottom() + 30],
        maxZoom: 13,
      });
  }
}

// ---------------------------------------------------------------- legend & about

function renderLegend() {
  const r = meta.radii_m[state.radiusIdx];
  const lo = [0, ...breaks];
  const cov = COV_COLORS.map(
    (c, i) =>
      `<li><span class="sw" style="background:${c}"></span>${i === COV_COLORS.length - 1 ? `über ${fmtPct(lo[i], 0)}` : `${fmtPct(lo[i], 0)} – ${fmtPct(breaks[i], 0)}`}</li>`,
  ).join('');
  const dist = DIST_COLORS.map(
    (c, i) =>
      `<li><span class="sw" style="background:${c}"></span>${i < DIST_BREAKS.length ? `bis ${fmtM(DIST_BREAKS[i])}` : `über ${fmtM(DIST_BREAKS[DIST_BREAKS.length - 1])}`}</li>`,
  ).join('');
  $('legend').innerHTML = `
    <h3>Flächen: Anteil Einwohner mit Defi in ${r} m</h3>
    <ul class="de-leg">${cov}</ul>
    <p class="de-hint">Farbstufen = Fünftel aller Kreise bei der aktuellen Einstellung.</p>
    ${map.hasLayer(gridLayer) ? `<h3>Raster: Weg zum nächsten Defi (Median je km²)</h3><ul class="de-leg">${dist}</ul>` : ''}
    <h3>Defibrillatoren</h3>
    <ul class="de-leg">${AVAIL.map((a, i) => `<li><span class="dot" style="background:${AVAIL_COLOR[i]}"></span>${a}</li>`).join('')}
    <li><span class="dot ring"></span>aus amtlicher/kommunaler Liste</li>
    <li><span class="de-rec mini"><span>1</span></span>Vorschlag für neuen Standort</li></ul>`;
}

function renderAbout() {
  const rows = meta.sources
    .filter((s) => !s.error)
    .sort((a, b) => b.in_germany - a.in_germany)
    .map((s) => {
      const u = safeUrl(s.url);
      return `<tr><td>${u ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(s.name)}</a>` : esc(s.name)}<br><small>${esc(s.area ?? '')} · Stand ${esc(s.snapshot ?? '–')} · ${esc(s.license ?? 'Lizenz unbekannt')}</small></td><td>${fmtInt(s.n_raw)}</td><td>${s.kind === 'osm' ? '–' : fmtInt(s.n_already_known)}</td><td>${fmtInt(s.n_after_dedupe)}</td></tr>`;
    })
    .join('');
  const failed = meta.sources.filter((s) => s.error);
  $('about').innerHTML = `
    <p><b>Frage:</b> Wie viele Menschen erreichen zu Fuß in kurzer Zeit einen öffentlich zugänglichen Defibrillator? Für jede bewohnte 100-m-Zelle des Zensus 2022 (${fmtInt(meta.totals.cells)} Zellen, ${fmtInt(meta.totals.pop)} Einwohner) wird der nächste Defi gesucht: Luftlinie × ${String(meta.detour_factor).replace('.', ',')} als Schätzung für den Fußweg.</p>
    <p><b>Szenarien:</b> ${(Object.keys(SCENARIO_LABEL) as Scenario[]).map((s) => `${SCENARIO_SHORT[s]} = ${SCENARIO_LABEL[s]}`).join('; ')}. In „Tag“ und „Nacht“ zählt nur OpenStreetMap; amtliche Listen werden in „alle Quellen“ zusätzlich gezählt, damit sichtbar wird, wie viel die Datenlücke ausmacht.</p>
    <h4>Datenquellen</h4>
    <table class="de-table de-src"><thead><tr><th>Quelle</th><th>Einträge</th><th>schon in OSM</th><th>neu</th></tr></thead><tbody>${rows}</tbody></table>
    <p class="de-hint">„schon in OSM“: weniger als 50 m von einem OSM-Defi entfernt, wird als derselbe Defi gezählt.</p>
    ${failed.length ? `<p class="de-hint">Nicht geladen: ${failed.map((s) => esc(s.name)).join(', ')}.</p>` : ''}
    <h4>Grenzen</h4>
    <ul>
      <li>OpenStreetMap ist unvollständig und regional sehr unterschiedlich gepflegt. Unterschiede zwischen Regionen zeigen auch, wie fleißig dort eingetragen wurde.</li>
      <li>Öffnungszeiten fehlen bei vielen Geräten; „Nacht“ ist deshalb eine Untergrenze.</li>
      <li>Fußweg = Luftlinie × Umwegfaktor, keine echte Wegberechnung. Grenzen: ${esc(meta.boundaries)}. Einwohner: ${esc(meta.census_attribution)}.</li>
      <li>Kein Notfall-Werkzeug. Im Notfall zuerst <b>112</b> anrufen; die Leitstelle kennt oft weitere Defis.</li>
    </ul>
    <p class="de-hint">Berechnet am ${esc(meta.generated_at.slice(0, 10))}. Verbesserungen bitte direkt in <a href="https://www.openstreetmap.org" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> oder über <a href="https://openaedmap.org" target="_blank" rel="noopener noreferrer">OpenAEDMap</a> eintragen.</p>`;
}

// ---------------------------------------------------------------- my location

const N_NEAR = 10;
const ARRIVED_M = 20;

interface Near {
  r: AedRow;
  d: number;
  counts: boolean;
}

function nearestAeds(lat: number, lon: number, n = N_NEAR): Near[] {
  const bit = ['all', 'night_strict', 'night_optimistic', 'all_sources'].indexOf(state.scenario);
  const cosLat = Math.cos((lat * Math.PI) / 180);
  // cheap planar pre-sort over all sites, exact distance for the closest ones
  const rough: { r: AedRow; q: number }[] = [];
  for (const r of aedRows) {
    if (!((r[3] >> 3) & 1)) continue; // public sites only
    const dy = r[1] - lat;
    const dx = (r[0] - lon) * cosLat;
    rough.push({ r, q: dx * dx + dy * dy });
  }
  rough.sort((a, b) => a.q - b.q);
  return rough
    .slice(0, n * 3)
    .map(({ r }) => ({ r, d: haversineM(lat, lon, r[1], r[0]), counts: !!((r[3] >> bit) & 1) }))
    .sort((a, b) => a.d - b.d)
    .slice(0, n);
}

function bearingDeg(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const rad = Math.PI / 180;
  const y = Math.sin((lon2 - lon1) * rad) * Math.cos(lat2 * rad);
  const x =
    Math.cos(lat1 * rad) * Math.sin(lat2 * rad) -
    Math.sin(lat1 * rad) * Math.cos(lat2 * rad) * Math.cos((lon2 - lon1) * rad);
  return ((Math.atan2(y, x) / rad) + 360) % 360;
}
const COMPASS = ['Norden', 'Nordosten', 'Osten', 'Südosten', 'Süden', 'Südwesten', 'Westen', 'Nordwesten'];
const compassWord = (b: number) => COMPASS[Math.round(b / 45) % 8];
const walkMin = (straight: number) => Math.max(1, Math.round((straight * meta.detour_factor) / WALK_M_PER_MIN));

function navLinks(fromLat: number, fromLon: number, r: AedRow) {
  const to = `${r[1].toFixed(6)},${r[0].toFixed(6)}`;
  const from = `${fromLat.toFixed(6)},${fromLon.toFixed(6)}`;
  return {
    google: `https://www.google.com/maps/dir/?api=1&origin=${from}&destination=${to}&travelmode=walking`,
    apple: `https://maps.apple.com/?saddr=${from}&daddr=${to}&dirflg=w`,
    osm: `https://www.openstreetmap.org/directions?engine=fossgis_osrm_foot&route=${encodeURIComponent(`${from};${to}`)}`,
  };
}
const isApple = () => /iPhone|iPad|iPod|Macintosh/.test(navigator.userAgent) && 'ontouchend' in document;

const near = {
  active: false,
  lat: 0,
  lon: 0,
  fromGps: false,
  list: [] as Near[],
  sel: -1,
  area: null as { p: AreaProps; level: 'kreis' | 'gemeinde' } | null,
  watch: null as number | null,
  heading: null as number | null,
};
const nearLayer = L.layerGroup().addTo(map);

function drawNearMarkers() {
  nearLayer.clearLayers();
  youLayer.clearLayers();
  L.circleMarker([near.lat, near.lon], { pane: 'points', radius: 9, color: '#fff', weight: 3, fillColor: '#1565c0', fillOpacity: 1 })
    .bindTooltip(near.fromGps ? 'Dein Standort' : 'Gewählter Ort')
    .addTo(youLayer);
  if (near.sel >= 0) {
    const t = near.list[near.sel].r;
    L.polyline(
      [
        [near.lat, near.lon],
        [t[1], t[0]],
      ],
      { pane: 'points', color: '#1565c0', weight: 3, dashArray: '6 8' },
    ).addTo(youLayer);
  }
  near.list.forEach((n, i) => {
    const m = L.marker([n.r[1], n.r[0]], {
      pane: 'points',
      zIndexOffset: i === near.sel ? 1000 : 0,
      icon: L.divIcon({
        className: 'nb-pin' + (i === near.sel ? ' sel' : ''),
        html: `<span style="--c:${AVAIL_COLOR[n.r[4]]}">${i + 1}</span>`,
        iconSize: [30, 30],
      }),
      title: `${i + 1}: ${n.r[5] || 'Defibrillator'}`,
    });
    m.on('click', () => selectNear(i, true));
    m.addTo(nearLayer);
  });
}

function nearItem(n: Near, i: number): string {
  const sel = i === near.sel;
  const head = `<button type="button" class="nb-item${sel ? ' sel' : ''}" data-i="${i}" aria-expanded="${sel}">
      <span class="nb-num" style="--c:${AVAIL_COLOR[n.r[4]]}">${i + 1}</span>
      <span class="nb-main"><b>${esc(n.r[5] || 'Defibrillator')}</b>
        <span class="nb-chip" style="--c:${AVAIL_COLOR[n.r[4]]}">${AVAIL[n.r[4]]}</span></span>
      <span class="nb-dist"><b>${fmtM(n.d)}</b><small>ca. ${walkMin(n.d)} min</small></span>
    </button>`;
  if (!sel) return `<li>${head}</li>`;
  const l = navLinks(near.lat, near.lon, n.r);
  const primary = isApple() ? l.apple : l.google;
  const s = meta.sources[n.r[2]];
  const details = [
    n.r[6] ? `Öffnungszeiten: ${esc(n.r[6])}` : 'Öffnungszeiten: nicht angegeben',
    n.r[7] ? `Zugang: ${esc(n.r[7])}` : '',
    n.r[10] === 'no' ? 'draußen' : n.r[10] === 'yes' ? 'innen' : '',
    n.r[9] ? `Betreiber: ${esc(n.r[9])}` : '',
    `Quelle: ${esc(s?.name ?? '')}`,
  ].filter(Boolean);
  const warn =
    n.r[4] === 2 ? '' : `<p class="nb-warn">${n.r[4] === 1 ? 'Nur zu bestimmten Zeiten zugänglich.' : 'Ob und wann er zugänglich ist, ist nicht bekannt.'}</p>`;
  return `<li>${head}
    <div class="nb-detail">
      ${warn}
      <a class="nb-go" href="${esc(primary)}" target="_blank" rel="noopener noreferrer">Navigation starten <small>(${isApple() ? 'Apple Karten' : 'Google Maps'}, zu Fuß)</small></a>
      <div class="nb-actions">
        <button type="button" class="nb-btn" id="btn-live">${near.watch != null ? 'Live-Richtung beenden' : 'Live-Richtung (Kompass)'}</button>
        <button type="button" class="nb-btn" id="btn-show">Auf Karte zeigen</button>
      </div>
      <div id="live" class="nb-live" ${near.watch != null ? '' : 'hidden'}></div>
      <p class="nb-alt">Andere App: <a href="${esc(l.google)}" target="_blank" rel="noopener noreferrer">Google Maps</a> · <a href="${esc(l.apple)}" target="_blank" rel="noopener noreferrer">Apple Karten</a> · <a href="${esc(l.osm)}" target="_blank" rel="noopener noreferrer">OpenStreetMap</a></p>
      <p class="nb-meta">${details.join(' · ')}</p>
    </div></li>`;
}

function renderNear() {
  const a = near.area;
  $('info').innerHTML = `
    <div class="nb">
      <div class="nb-112"><a href="tel:112">Notruf 112</a><span>Im Notfall zuerst anrufen und mit der Herzdruckmassage beginnen. Eine zweite Person holt den Defi.</span></div>
      <div class="nb-head">
        <h2>Defis in deiner Nähe</h2>
        <button type="button" class="nb-close" id="btn-near-close" aria-label="Liste schließen">✕</button>
      </div>
      <p class="de-hint">${near.fromGps ? 'Ab deinem Standort' : 'Ab dem gewählten Ort'} · Luftlinie, Fußweg geschätzt (× ${String(meta.detour_factor).replace('.', ',')}, 5 km/h) · Daten unvollständig</p>
      ${near.list.length ? `<ol class="nb-list">${near.list.map(nearItem).join('')}</ol>` : '<p>Keine öffentlichen Defis in den Daten gefunden.</p>'}
      ${a ? `<button type="button" class="nb-area" id="btn-near-area">Wie gut ist ${esc(a.p.name)} versorgt? <b>${fmtPct(rateOf(a.p))}</b> in ${meta.radii_m[state.radiusIdx]} m →</button>` : ''}
      <p class="de-hint">Fehlt ein Defi? Eintragen in <a href="https://www.openstreetmap.org" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> – dann erscheint er beim nächsten Update.</p>
    </div>`;
  $('info').querySelectorAll<HTMLButtonElement>('.nb-item').forEach((b) =>
    b.addEventListener('click', () => selectNear(+b.dataset.i!, false)),
  );
  $('btn-near-close').addEventListener('click', closeNear);
  if (a) $('btn-near-area').addEventListener('click', () => {
    const area = a;
    closeNear();
    select(area.p, area.level);
  });
  document.getElementById('btn-show')?.addEventListener('click', () => {
    const t = near.list[near.sel].r;
    if (window.innerWidth < 900) $('panel').classList.add('collapsed');
    setTimeout(() => map.flyTo([t[1], t[0]], 18), 220);
  });
  document.getElementById('btn-live')?.addEventListener('click', toggleLive);
  if (near.watch != null) updateLive();
}

function frameNear(indices: number[]) {
  const pts: L.LatLngExpression[] = [[near.lat, near.lon], ...indices.map((i) => [near.list[i].r[1], near.list[i].r[0]] as L.LatLngExpression)];
  map.flyToBounds(L.latLngBounds(pts).pad(0.2), {
    paddingTopLeft: [24, 70],
    paddingBottomRight: [24, coveredBottom() + 24],
    maxZoom: 17,
  });
}

function selectNear(i: number, fromMap: boolean) {
  near.sel = near.sel === i && !fromMap ? -1 : i;
  if (near.sel < 0) stopLive();
  drawNearMarkers();
  renderNear();
  openPanel();
  if (near.sel >= 0) {
    frameNear([near.sel]);
    document.querySelector('.nb-item.sel')?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }
}

async function locate(lat: number, lon: number, fromGps: boolean) {
  stopLive();
  Object.assign(near, { active: true, lat, lon, fromGps, sel: -1, area: null });
  near.list = nearestAeds(lat, lon);
  document.body.classList.add('near-mode');
  $('handle-label').textContent = 'Defis in deiner Nähe';
  recLayer.clearLayers();
  drawNearMarkers();
  renderNear();
  openPanel();
  frameNear(near.list.slice(0, 3).map((_, i) => i));
  $('panel-body').scrollTop = 0;
  // municipality for the "how well supplied" link (needs the state file, loaded lazily)
  const kreis = findArea(kreise, lat, lon);
  if (kreis) {
    const gem = findArea(await ensureGemeinden(kreis.properties.ags.slice(0, 2)), lat, lon);
    near.area = gem ? { p: gem.properties, level: 'gemeinde' } : { p: kreis.properties, level: 'kreis' };
    if (near.active) renderNear();
  }
}

function closeNear() {
  stopLive();
  near.active = false;
  nearLayer.clearLayers();
  youLayer.clearLayers();
  document.body.classList.remove('near-mode');
  $('handle-label').textContent = 'Übersicht und Einstellungen';
  state.selected ? renderSelected() : renderOverview();
  buildRecs();
}

// ---- live direction: GPS position + compass, no routing (straight-line arrow)

function onOrientation(e: DeviceOrientationEvent) {
  const ios = (e as DeviceOrientationEvent & { webkitCompassHeading?: number }).webkitCompassHeading;
  if (typeof ios === 'number') near.heading = ios;
  else if (e.absolute && e.alpha != null) near.heading = (360 - e.alpha) % 360;
  updateLive();
}

async function toggleLive() {
  if (near.watch != null) {
    stopLive();
    renderNear();
    return;
  }
  if (!('geolocation' in navigator)) return;
  const Ori = window.DeviceOrientationEvent as unknown as { requestPermission?: () => Promise<string> };
  if (typeof Ori?.requestPermission === 'function') {
    try {
      await Ori.requestPermission();
    } catch {
      /* compass refused: arrow is shown relative to north */
    }
  }
  window.addEventListener('deviceorientationabsolute', onOrientation as EventListener);
  window.addEventListener('deviceorientation', onOrientation as EventListener);
  near.watch = navigator.geolocation.watchPosition(
    (pos) => {
      near.lat = pos.coords.latitude;
      near.lon = pos.coords.longitude;
      near.fromGps = true;
      const t = near.list[near.sel];
      if (t) t.d = haversineM(near.lat, near.lon, t.r[1], t.r[0]);
      drawNearMarkers();
      updateLive();
      if (t) map.panTo([near.lat, near.lon], { animate: true });
    },
    () => {
      stopLive();
      const el = document.getElementById('live');
      if (el) {
        el.hidden = false;
        el.innerHTML = '<p class="nb-warn">Live-Richtung braucht die Standortfreigabe. Bitte im Browser erlauben.</p>';
      }
    },
    { enableHighAccuracy: true, maximumAge: 2000, timeout: 20000 },
  );
  renderNear();
}

function stopLive() {
  if (near.watch != null) navigator.geolocation.clearWatch(near.watch);
  near.watch = null;
  near.heading = null;
  window.removeEventListener('deviceorientationabsolute', onOrientation as EventListener);
  window.removeEventListener('deviceorientation', onOrientation as EventListener);
}

function updateLive() {
  const el = document.getElementById('live');
  const t = near.list[near.sel];
  if (!el || !t || near.watch == null) return;
  const d = haversineM(near.lat, near.lon, t.r[1], t.r[0]);
  const b = bearingDeg(near.lat, near.lon, t.r[1], t.r[0]);
  const rel = near.heading == null ? b : (b - near.heading + 360) % 360;
  el.hidden = false;
  el.innerHTML =
    d <= ARRIVED_M
      ? `<p class="nb-arrived">Du bist da. Laut Eintrag: ${esc(t.r[5] || 'Defibrillator')}</p>`
      : `<svg class="nb-arrow" viewBox="0 0 64 64" style="transform:rotate(${rel.toFixed(0)}deg)" aria-hidden="true"><path d="M32 4 L54 56 L32 44 L10 56 Z" fill="currentColor"/></svg>
         <div class="nb-live-txt"><b>${fmtM(d)}</b> Luftlinie Richtung ${compassWord(b)}<br>
         <small>${near.heading == null ? 'Pfeil zeigt nach Norden ausgerichtet (kein Kompass). ' : 'Pfeil zeigt in Gehrichtung. '}Der echte Weg kann länger sein – für Straßen „Navigation starten“.</small></div>`;
}

/** Height of the map that the bottom sheet covers (mobile only). */
function coveredBottom(): number {
  const panel = $('panel');
  if (window.innerWidth >= 900 || panel.classList.contains('collapsed')) return 0;
  const mapRect = $('map').getBoundingClientRect();
  return Math.max(0, mapRect.bottom - panel.getBoundingClientRect().top);
}

function setupLocate() {
  const btn = $('btn-locate') as HTMLButtonElement;
  btn.addEventListener('click', () => {
    if (!('geolocation' in navigator)) {
      $('info').insertAdjacentHTML('afterbegin', '<p class="de-warn">Dein Browser kann den Standort nicht bestimmen. Tipp: lange auf die Karte drücken (bzw. rechts klicken), um einen Ort zu wählen.</p>');
      openPanel();
      return;
    }
    btn.disabled = true;
    btn.classList.add('busy');
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        btn.disabled = false;
        btn.classList.remove('busy');
        void locate(pos.coords.latitude, pos.coords.longitude, true);
      },
      (err) => {
        btn.disabled = false;
        btn.classList.remove('busy');
        const msg =
          err.code === err.PERMISSION_DENIED
            ? 'Standortzugriff wurde nicht erlaubt. Du kannst stattdessen lange auf die Karte drücken (bzw. rechts klicken), um einen Ort zu wählen.'
            : 'Standort konnte nicht bestimmt werden. Tipp: lange auf die Karte drücken (bzw. rechts klicken), um einen Ort zu wählen.';
        $('info').insertAdjacentHTML('afterbegin', `<p class="de-warn">${esc(msg)}</p>`);
        openPanel();
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 },
    );
  });
  map.on('contextmenu', (e: L.LeafletMouseEvent) => void locate(e.latlng.lat, e.latlng.lng, false));
}

// ---------------------------------------------------------------- panel toggle (mobile)

function openPanel() {
  const p = $('panel');
  p.classList.remove('collapsed');
  $('panel-toggle').setAttribute('aria-expanded', 'true');
}
function setupPanel() {
  $('panel-toggle').addEventListener('click', () => {
    const p = $('panel');
    const collapsed = p.classList.toggle('collapsed');
    $('panel-toggle').setAttribute('aria-expanded', String(!collapsed));
    setTimeout(() => map.invalidateSize(), 250);
  });
}

// ---------------------------------------------------------------- search

function setupSearch() {
  const list = $('search-list');
  const entries = [
    ...laender.features.map((f) => ({ label: `${f.properties.name} (Bundesland)`, p: f.properties, lvl: 'land' as const })),
    ...kreise.features.map((f) => ({ label: `${f.properties.name} (${f.properties.type})`, p: f.properties, lvl: 'kreis' as const })),
  ];
  list.innerHTML = entries.map((e) => `<option value="${esc(e.label)}"></option>`).join('');
  const input = $('search') as HTMLInputElement;
  const go = () => {
    const v = input.value.trim().toLowerCase();
    if (!v) return;
    const hit = entries.find((e) => e.label.toLowerCase() === v) ?? entries.find((e) => e.label.toLowerCase().startsWith(v)) ?? entries.find((e) => e.label.toLowerCase().includes(v));
    if (hit) {
      select(hit.p, hit.lvl);
      input.blur();
    }
  };
  input.addEventListener('change', go);
  input.addEventListener('keydown', (e) => e.key === 'Enter' && go());
}

// ---------------------------------------------------------------- init

async function init() {
  $('info').innerHTML = '<p class="de-loading">Lade Deutschland-Daten …</p>';
  try {
    [meta, laender, kreise] = await Promise.all([
      getJson<Meta>('meta.json'),
      getJson<Geo>('laender.geojson'),
      getJson<Geo>('kreise.geojson'),
    ]);
  } catch (e) {
    $('info').innerHTML = `<p class="de-warn">Daten konnten nicht geladen werden (${esc((e as Error).message)}).</p>`;
    return;
  }
  laender.features.forEach((f) => landBounds.set(f.properties.ags, L.geoJSON(f).getBounds()));

  const selR = $('sel-radius') as HTMLSelectElement;
  selR.innerHTML = meta.radii_m.map((r, i) => `<option value="${i}">${r} m (ca. ${Math.round((2 * r) / WALK_M_PER_MIN)} min hin und zurück)</option>`).join('');
  selR.value = String(state.radiusIdx);
  selR.addEventListener('change', () => {
    state.radiusIdx = +selR.value;
    restyle();
  });
  const selS = $('sel-scenario') as HTMLSelectElement;
  selS.innerHTML = meta.scenarios.map((s) => `<option value="${s}">${SCENARIO_SHORT[s]}</option>`).join('');
  selS.value = state.scenario;
  selS.title = SCENARIO_LABEL[state.scenario];
  selS.addEventListener('change', () => {
    state.scenario = selS.value as Scenario;
    selS.title = SCENARIO_LABEL[state.scenario];
    buildAeds();
    restyle();
  });

  computeBreaks();
  landLayer = L.geoJSON(laender, {
    style: { pane: 'areas', renderer: canvas, weight: 1.6, color: '#333', fill: false, interactive: false } as L.PathOptions,
  }).addTo(map);
  kreisLayer = L.geoJSON(kreise, { style: areaStyle as L.StyleFunction, onEachFeature: bindArea('kreis') }).addTo(map);
  landLayer.bringToFront();

  renderLegend();
  renderOverview();
  renderAbout();
  setupPanel();
  if (window.innerWidth < 900) {
    $('panel').classList.add('collapsed');
    $('panel-toggle').setAttribute('aria-expanded', 'false');
  }
  setupLocate();
  setupSearch();

  ($('chk-aed') as HTMLInputElement).addEventListener('change', () => void updateDetail());
  ($('chk-rec') as HTMLInputElement).addEventListener('change', buildRecs);
  ($('chk-grid') as HTMLInputElement).addEventListener('change', (e) => {
    if ((e.target as HTMLInputElement).checked) {
      gridLayer.addTo(map);
      void drawGrid();
    } else {
      map.removeLayer(gridLayer);
    }
    restyle();
  });
  map.on('moveend', () => void updateDetail());
  map.on('zoomend', () => {
    kreisLayer?.setStyle(areaStyle as L.StyleFunction);
    gemLayers.forEach((l) => l.setStyle(areaStyle as L.StyleFunction));
  });
  map.fitBounds(L.geoJSON(laender).getBounds(), { paddingBottomRight: [10, coveredBottom()], paddingTopLeft: [10, 10] });

  // AED points last (largest file)
  try {
    const a = await getJson<{ rows: AedRow[] }>('aeds.json');
    aedRows = a.rows;
    buildAeds();
    void updateDetail();
  } catch (e) {
    console.error(e);
  }
  const params = new URLSearchParams(location.search);
  if (params.get('locate') === '1') ($('btn-locate') as HTMLButtonElement).click();
}

void init();
