// The map: background, areas, squares, AEDs, suggestions, selection, clicks.
// Zoomed out: districts (or 1 km squares); from zoom 9 municipalities and AEDs; from zoom 12 the
// populated 100 m cells. All data below the district level are loaded when they come into view.
import L from 'leaflet';

import { AED_FILL, BLUE, COVERAGE, NAVY, NO_DATA, WHITE } from './brand';
import { cellAt, CellSet, GridSet, paintCells, paintGrid, toWorld, type CellHit, type CellScenario, type Tile } from './cells';
import { TILE_ATTRIBUTION, TILE_MAX_ZOOM, TILE_URL } from './config';
import { hatchInView, hatchLayer } from './hints';
import {
  counts, kreise, kreisOf, laender, loadAeds, loadCells, loadGemeinden, loadGrid, meta,
  type Aed, type Area, type AreaProps, type Areas,
} from './national-data';
import { $, fmtPct, h, reducedMotion } from './national-format';
import { contains, outlineOf } from './national-geo';
import { hideNames, showNames } from './national-names';
import { aedName, aedPopup, ACCESS_TEXT, cellPopup, hoverText, recPopup } from './national-popup';
import { emit, on, radius, rateOf, state, type Selection } from './national-state';
import { CanvasTiles } from './national-tiles';

const DETAIL_ZOOM = 9; // municipalities and AEDs
const CELL_ZOOM = 12; // 100 m cells
const SMALL_AED = 11; // below this zoom AEDs are plain dots

/** Sidebar layout (otherwise the panel is a bottom sheet). Same condition as in national.css. */
export const wide = matchMedia('(min-width: 900px), (min-width: 640px) and (max-height: 520px)');

// ---------------------------------------------------------------- map and background

const calm = reducedMotion();
export const map = L.map('map', {
  zoomControl: false,
  minZoom: 5,
  maxZoom: TILE_MAX_ZOOM,
  zoomAnimation: !calm,
  fadeAnimation: !calm,
  markerZoomAnimation: !calm,
  inertia: !calm,
}).setView([51.1, 10.4], 6);
L.control.zoom({ position: 'topright', zoomInTitle: 'Näher heran', zoomOutTitle: 'Weiter weg' }).addTo(map);
map.attributionControl
  .setPrefix(false)
  .addAttribution(TILE_ATTRIBUTION) // background and most AEDs
  .addAttribution('amtliche Defi-Listen')
  .addAttribution('Einwohner: © Destatis')
  .addAttribution('Grenzen: © GeoBasis-DE/BKG');

/** Background tiles are optional: without them (offline, blocked) the plain map shows place names. */
let hasTiles = false;
let noTiles = false;
const background = L.tileLayer(TILE_URL, { maxZoom: TILE_MAX_ZOOM });
function setupBackground(): void {
  let failed = 0;
  background.on('tileload', () => {
    if (hasTiles) return;
    hasTiles = true;
    noTiles = false;
    hideNames();
    symbols.repaint();
  });
  background.on('tileerror', () => {
    if (++failed < 4 || hasTiles) return;
    map.removeLayer(background); // no further requests; tried again when the device is online
    failed = 0;
    noTiles = true;
    names();
  });
  window.addEventListener('online', () => background.addTo(map));
  background.addTo(map);
}

for (const [name, z] of Object.entries({ areas: 350, hatch: 360, symbols: 380, outline: 390, names: 395 })) {
  map.createPane(name).style.zIndex = String(z);
}

// ---------------------------------------------------------------- what is visible

/** plain: only borders and AEDs, for finding the way to an AED nearby. */
type Mode = 'plain' | 'areas' | 'squares' | 'cells';
/** Zoom of the visible tiles; the map itself may be in between (see fit). */
const zoom = (): number => Math.round(map.getZoom());
const mode = (z = zoom()): Mode =>
  state.near ? 'plain' : z >= CELL_ZOOM ? 'cells' : state.squares ? 'squares' : 'areas';
const cellScenario = (): CellScenario => (state.view === 'night_strict' ? 'night_strict' : 'all');
const boxes = new Map<string, L.LatLngBounds>(); // districts

/** Everything the legend needs to know about the current picture. */
export const visible = () => ({
  mode: mode(),
  detail: zoom() >= DETAIL_ZOOM,
  aeds: state.showAeds && zoom() >= DETAIL_ZOOM,
  aedAccess: zoom() >= SMALL_AED,
  recs: recLayer.getLayers().length > 0,
  hatch: hatchInView(map.getBounds(), boxes),
});

/** Class limits of the coverage colours: fifths of all districts, so every colour is in use. */
export let breaks: number[] = [];
function computeBreaks(): void {
  const rates = kreise.features.map((f) => rateOf(f.properties) ?? 0).sort((a, b) => a - b);
  breaks = [0.2, 0.4, 0.6, 0.8].map((q) => rates[Math.floor(q * rates.length)]);
}
function coverageColor(rate: number | null): string {
  if (rate === null) return NO_DATA;
  const k = breaks.findIndex((b) => rate <= b);
  return COVERAGE[k < 0 ? COVERAGE.length - 1 : k];
}

// ---------------------------------------------------------------- areas

const areaCanvas = L.canvas({ pane: 'areas', padding: 0.3 });
const areaLayer = (areas: Area[], style: L.StyleFunction): L.GeoJSON =>
  L.geoJSON({ type: 'FeatureCollection', features: areas } as Areas, {
    interactive: false,
    style: (f) => ({ pane: 'areas', renderer: areaCanvas, ...style(f) }),
  });

const kreisStyle = (f?: GeoJSON.Feature): L.PathOptions => {
  if (zoom() >= DETAIL_ZOOM) return { fill: false, color: NAVY, weight: 1.4, opacity: 0.55 };
  if (mode() !== 'areas') return { fill: false, color: NAVY, weight: 0.5, opacity: 0.35 };
  return { fill: true, fillColor: coverageColor(rateOf((f as Area).properties)), fillOpacity: 0.92, color: WHITE, weight: 0.7, opacity: 1 };
};
const gemeindeStyle = (f?: GeoJSON.Feature): L.PathOptions =>
  mode() === 'areas'
    ? { fill: true, fillColor: coverageColor(rateOf((f as Area).properties)), fillOpacity: 0.85, color: WHITE, weight: 0.7, opacity: 1 }
    : { fill: false, color: NAVY, weight: 0.8, opacity: 0.3 };
const landStyle = (): L.PathOptions => ({ fill: false, stroke: zoom() < DETAIL_ZOOM, color: NAVY, weight: 1, opacity: 0.7 });

let kreisLayer: L.GeoJSON;
let landLayer: L.GeoJSON;
let hatch: L.GeoJSON;
const gemeinden = new Map<string, Area[]>(); // by district
const gemLayers = new Map<string, L.GeoJSON>(); // by district, only those in view

async function gemeindenOf(kreis: string): Promise<Area[]> {
  if (!gemeinden.has(kreis)) {
    const { features } = await loadGemeinden(kreis.slice(0, 2));
    if (!gemeinden.has(kreis)) {
      for (const f of features) {
        const ags = f.properties.ags.slice(0, 5);
        gemeinden.set(ags, [...(gemeinden.get(ags) ?? []), f]);
      }
    }
  }
  return gemeinden.get(kreis) ?? [];
}

/** The overview uses coarse district outlines; close up they are replaced by the exact ones. */
const exact = new Set<string>();
function refine(ags: string, parts: Area[]): void {
  if (exact.has(ags) || !parts.length) return;
  exact.add(ags);
  const coordinates = outlineOf(parts);
  const update = (l: L.Layer) => {
    const shape = l as L.Polygon<AreaProps>;
    if (shape.feature?.properties.ags !== ags) return;
    shape.feature.geometry = { type: 'Polygon', coordinates };
    shape.setLatLngs(L.GeoJSON.coordsToLatLngs(coordinates, 1) as L.LatLng[][]);
    boxes.set(ags, shape.getBounds());
  };
  kreisLayer.eachLayer(update);
  hatch.eachLayer(update);
  if (state.selected?.p.ags === ags) drawSelection();
}

// ---------------------------------------------------------------- squares and AEDs (canvas tiles)

const cells = new Map<string, CellSet>();
const grids = new Map<string, GridSet>();
let aeds: Aed[] = [];
let aedPos = new Float64Array();

const AED_RADIUS: Record<number, number> = { 9: 2.6, 10: 3.2, 11: 4.2, 12: 4.4, 13: 5.8, 14: 7.2, 15: 8.5 };

function paintAeds(ctx: CanvasRenderingContext2D, t: Tile): void {
  const world = 256 * 2 ** t.z;
  const r = AED_RADIUS[t.z] ?? 9.5;
  const rim = r < 4 ? 0.8 : r < 5 ? 1.3 : 1.8;
  const reach = r + rim;
  const disc = (x: number, y: number, radius: number, color: string, from = 0, to = 2 * Math.PI) => {
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(x, y, radius, from, to);
    ctx.fill();
  };
  aeds.forEach((a, i) => {
    const x = aedPos[2 * i] * world - t.x0;
    const y = aedPos[2 * i + 1] * world - t.y0;
    if (x < -reach || y < -reach || x > t.size + reach || y > t.size + reach) return;
    ctx.globalAlpha = counts(a, state.view) ? 1 : 0.4;
    disc(x, y, reach, WHITE);
    disc(x, y, r, NAVY);
    const fill = AED_FILL[a.avail];
    if (t.z < SMALL_AED || fill === 1) return;
    disc(x, y, r * 0.62, WHITE);
    if (fill > 0) disc(x, y, r * 0.7, NAVY, Math.PI / 2, (3 * Math.PI) / 2);
  });
  ctx.globalAlpha = 1;
}

const symbols = new CanvasTiles(
  (ctx, t) => {
    const m = mode(t.z);
    // the closer the zoom, the more of the background map shines through the cells
    if (m === 'cells') paintCells(ctx, t, cells.values(), cellScenario(), radius(), hasTiles ? Math.min(0.75, Math.max(0, (t.z - 13) * 0.25)) : 0);
    if (m === 'squares') paintGrid(ctx, t, grids.values(), cellScenario());
    if (state.showAeds && t.z >= DETAIL_ZOOM) paintAeds(ctx, t);
  },
  { pane: 'symbols' },
);

let pending = 0;
/** Load something for the picture, tell the user if it takes a while, then paint again. */
async function fetchFor<T>(work: Promise<T>, use: (data: T) => void): Promise<void> {
  pending++;
  const slow = setTimeout(() => status('Karte wird geladen …'), 500);
  try {
    use(await work);
    symbols.repaint();
  } catch (e) {
    console.warn(e);
    status('Ein Teil der Karte konnte nicht geladen werden.');
    return;
  } finally {
    clearTimeout(slow);
    pending--;
  }
  if (!pending) status('');
}
function status(text: string): void {
  $('map-status').textContent = text;
}

// ---------------------------------------------------------------- keeping the picture up to date

/** Styles depend on zoom, view and distance: only set them again when one of these changes. */
let styled = '';
function restyle(): void {
  const z = zoom();
  const key = [mode(), z >= DETAIL_ZOOM, z >= SMALL_AED, state.view, state.radiusIdx, state.showAeds].join();
  if (key === styled) return;
  styled = key;
  map.getContainer().classList.toggle('far', z < SMALL_AED);
  map.getContainer().dataset.mode = mode();
  kreisLayer.setStyle(kreisStyle);
  landLayer.setStyle(landStyle);
  gemLayers.forEach((l) => l.setStyle(gemeindeStyle));
  veil?.setStyle(veilStyle());
  symbols.repaint();
}

async function refresh(): Promise<void> {
  restyle();
  const z = zoom();
  const view = map.getBounds().pad(0.1);
  const inView = [...boxes].filter(([, box]) => box.intersects(view)).map(([ags]) => ags);
  const symbolsNeeded = mode() === 'cells' || mode() === 'squares' || (state.showAeds && z >= DETAIL_ZOOM);
  if (symbolsNeeded !== map.hasLayer(symbols)) symbolsNeeded ? symbols.addTo(map) : symbols.remove();

  if (mode() === 'cells') {
    const missing = inView.filter((ags) => !cells.has(ags));
    missing.forEach((ags) => void fetchFor(loadCells(ags), (set) => cells.set(ags, set)));
  }
  if (mode() === 'squares') {
    const lands = new Set(z < 7 ? laender.features.map((f) => f.properties.ags) : inView.map((ags) => ags.slice(0, 2)));
    for (const land of lands) {
      if (!grids.has(land)) void fetchFor(loadGrid(land), (grid) => grids.set(land, new GridSet(grid)));
    }
  }

  const wanted = new Set(z >= DETAIL_ZOOM ? inView : []);
  for (const [ags, layer] of gemLayers) {
    if (!wanted.has(ags)) {
      layer.remove();
      gemLayers.delete(ags);
    }
  }
  await Promise.all(
    [...wanted].map(async (ags) => {
      const areas = await gemeindenOf(ags);
      refine(ags, areas);
      if (gemLayers.has(ags) || zoom() < DETAIL_ZOOM) return;
      gemLayers.set(ags, areaLayer(areas, gemeindeStyle).addTo(map));
    }),
  ).catch((e: unknown) => console.warn(e));
  kreisLayer.bringToFront();
  landLayer.bringToFront();
  if (noTiles) names();
}

/** Far out the names of large cities, close up those of all municipalities. */
function names(): void {
  const cities = kreise.features.filter(({ properties: p }) => /stadt/i.test(p.type) || /region/i.test(p.name));
  const areas = zoom() < DETAIL_ZOOM ? cities : [...gemLayers.keys()].flatMap((ags) => gemeinden.get(ags) ?? []);
  showNames(map, areas, recLayer.getLayers().map((m) => (m as L.Marker).getLatLng()));
}

// ---------------------------------------------------------------- selection and suggestions

const outline = L.layerGroup().addTo(map);
const recLayer = L.layerGroup().addTo(map);
const outlineSvg = L.svg({ pane: 'outline', padding: 0.5 });

function featureOf(s: Selection): Area | undefined {
  const { ags } = s.p;
  const list = { land: laender.features, kreis: kreise.features, gemeinde: gemeinden.get(ags.slice(0, 5)) ?? [] }[s.level];
  return list.find((f) => f.properties.ags === ags);
}

/** Everything outside the selected area is faded, except between the 100 m cells. */
let veil: L.Polygon | null = null;
const WORLD: L.LatLngTuple[] = [[-85, -180], [85, -180], [85, 180], [-85, 180]];
const veilStyle = (): L.PathOptions => ({ fillOpacity: mode() === 'cells' ? 0 : 0.6 });

function drawSelection(): void {
  outline.clearLayers();
  recLayer.clearLayers();
  veil = null;
  const s = state.selected;
  const f = s && !state.near && featureOf(s);
  if (!f) return;
  const rings = f.geometry.type === 'Polygon' ? f.geometry.coordinates : f.geometry.coordinates.flat();
  veil = L.polygon([WORLD, ...rings.map((r) => r.map(([lon, lat]): L.LatLngTuple => [lat, lon]))], {
    pane: 'outline', renderer: outlineSvg, interactive: false, stroke: false, fillColor: WHITE, ...veilStyle(),
  }).addTo(outline);
  for (const [color, weight] of [[WHITE, 6], [BLUE, 3]] as const) {
    L.geoJSON(f, { interactive: false, style: { renderer: outlineSvg, pane: 'outline', fill: false, color, weight, opacity: 1 } as L.PathOptions }).addTo(outline);
  }
  if (!state.showRecs || s.level === 'land') return;
  const kreis = kreisOf(s.p.ags);
  for (const r of (state.view === 'risk' ? kreis?.recs_risk : kreis?.recs) ?? []) {
    L.marker([r.lat, r.lon], {
      icon: L.divIcon({ className: 'rec', html: String(r.rank), iconSize: undefined }), // size: national.css
      title: `Vorschlag ${r.rank}: ${r.label}`,
      alt: `Vorschlag ${r.rank}: ${r.label}`,
      zIndexOffset: 1000 * (20 - r.rank), // number 1 on top
    })
      .bindPopup(() => recPopup(r, meta.recommendation.radius_m), popupOptions())
      .addTo(recLayer);
  }
}

/** Part of the map that an open bottom sheet covers (set by national-sheet.ts). */
let covered = 0;
export const setCovered = (px: number): void => void (covered = px);

/** Show an area as large as possible. Only here the zoom may be a fraction, the next step snaps back. */
export function fit(bounds: L.LatLngBounds, maxZoom = 13): void {
  const options: L.FitBoundsOptions = { paddingTopLeft: [16, wide.matches ? 16 : 52], paddingBottomRight: [16, covered ? covered + 12 : wide.matches ? 28 : 44], maxZoom };
  map.options.zoomSnap = 0.25;
  if (calm) map.fitBounds(bounds, { ...options, animate: false });
  else map.flyToBounds(bounds, { ...options, duration: 0.8 });
  map.options.zoomSnap = 1;
}
export function goTo(lat: number, lon: number, zoom: number): void {
  const p = L.latLng(lat, lon);
  fit(L.latLngBounds(p, p), zoom);
}
export const showGermany = (): void => fit(L.geoJSON(laender).getBounds());

export async function select(s: Selection | null, fly = true): Promise<void> {
  map.closePopup();
  state.near = false;
  state.selected = s;
  if (s?.level === 'gemeinde') await gemeindenOf(s.p.ags.slice(0, 5));
  emit('selection');
  const f = s && featureOf(s);
  if (fly) f ? fit(L.geoJSON(f).getBounds()) : showGermany();
}

// ---------------------------------------------------------------- clicks and hovering

/** Municipality at a point if its state file is loaded, otherwise the district. */
function areaAt(p: L.LatLng, detail = true): Selection | null {
  for (const f of kreise.features) {
    if (!boxes.get(f.properties.ags)!.contains(p) || !contains(f, p.lng, p.lat)) continue;
    const g = detail ? gemeinden.get(f.properties.ags)?.find((x) => contains(x, p.lng, p.lat)) : undefined;
    return g ? { p: g.properties, level: 'gemeinde' } : { p: f.properties, level: 'kreis' };
  }
  return null;
}
export async function gemeindeAt(lat: number, lon: number): Promise<Selection | null> {
  const p = L.latLng(lat, lon);
  const kreis = areaAt(p, false);
  if (kreis) await gemeindenOf(kreis.p.ags);
  return areaAt(p);
}

function aedAt(p: L.LatLng, reach: number): Aed | null {
  const z = zoom();
  if (!state.showAeds || z < DETAIL_ZOOM) return null;
  const world = 256 * 2 ** z;
  const [x, y] = toWorld(p.lng, p.lat);
  let best = ((AED_RADIUS[z] ?? 9.5) + reach) / world;
  let hit = -1;
  for (let i = 0; i < aeds.length; i++) {
    const d = Math.hypot(aedPos[2 * i] - x, aedPos[2 * i + 1] - y);
    if (d <= best) [best, hit] = [d, i];
  }
  return hit < 0 ? null : aeds[hit];
}
const cellUnder = (p: L.LatLng): CellHit | null => cellAt(cells.values(), ...toWorld(p.lng, p.lat), cellScenario());

function popupOptions(): L.PopupOptions {
  // never under the zoom buttons on the right (98 = buttons, margins of the popup and the map)
  const maxWidth = Math.min(290, map.getSize().x - 98);
  return { maxWidth, minWidth: 220, autoPanPaddingTopLeft: [12, 60], autoPanPaddingBottomRight: [56, covered + 12] };
}

const frame = L.layerGroup().addTo(map); // the cell whose popup is open
map.on('popupclose', () => frame.clearLayers());
const toLatLng = ([x, y]: [number, number]): L.LatLngTuple => [
  (Math.atan(Math.sinh(Math.PI * (1 - 2 * y))) * 180) / Math.PI,
  (x - 0.5) * 360,
];

/** A click (or Enter on the focused map): AED first, then cell, then area. */
function act(p: L.LatLng, reach: number): void {
  const aed = aedAt(p, reach);
  if (aed) {
    map.openPopup(aedPopup(aed), [aed.lat, aed.lon], { ...popupOptions(), offset: [0, -4] });
    return;
  }
  if (mode() === 'plain') return;
  const area = areaAt(p, zoom() >= DETAIL_ZOOM);
  if (mode() !== 'cells') {
    if (area) void select(area);
    return;
  }
  const hit = cellUnder(p);
  if (!hit && !area) return;
  map.openPopup(cellPopup(hit, area, (s) => void select(s)), p, popupOptions());
  if (hit) L.polygon(hit.ring.map(toLatLng), { pane: 'outline', renderer: outlineSvg, interactive: false, fill: false, color: NAVY, weight: 3.5 }).addTo(frame);
}

function setupPointer(): void {
  const coarse = matchMedia('(pointer: coarse)');
  map.on('click', (e) => act(e.latlng, coarse.matches ? 14 : 4));
  map.getContainer().addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && e.target === map.getContainer()) act(map.getCenter(), 14);
  });
  if (!matchMedia('(hover: hover)').matches) return;
  const tip = L.tooltip({ direction: 'top', offset: [0, -8], className: 'tip' });
  let next: L.LeafletMouseEvent | null = null;
  const show = () => {
    const e = next;
    next = null;
    if (!e) return;
    const aed = aedAt(e.latlng, 2);
    const cell = !aed && mode() === 'cells' ? cellUnder(e.latlng) : null;
    const area = !aed && (mode() === 'areas' || mode() === 'squares') ? areaAt(e.latlng, zoom() >= DETAIL_ZOOM) : null;
    map.getContainer().classList.toggle('pointing', !!(aed || cell || area));
    if (aed) tip.setContent(h('span', null, h('b', null, aedName(aed)), h('br'), ACCESS_TEXT[aed.avail]));
    else if (cell) tip.setContent(hoverText(cell.dist, cell.pop));
    else if (area) tip.setContent(h('span', null, h('b', null, area.p.name), h('br'), `${fmtPct(rateOf(area.p))} mit Defi in ${radius()} m`));
    else return void tip.remove();
    tip.setLatLng(e.latlng).addTo(map);
  };
  map.on('mousemove', (e) => {
    if (!next) requestAnimationFrame(show);
    next = e;
  });
  map.on('mouseout dragstart zoomstart', () => {
    next = null;
    tip.remove();
  });
}

// ---------------------------------------------------------------- start

export const publicAeds = (): readonly Aed[] => aeds;

/** Where the AEDs of the selected area come from if they are not in OpenStreetMap. */
export function sourceKinds(): string {
  const f = state.selected && featureOf(state.selected);
  const listed = aeds.filter((a) => a.source.kind !== 'osm' && counts(a, 'all') && (!f || contains(f, a.lon, a.lat)));
  const has = (kind: string) => listed.some((a) => a.source.kind === kind);
  if (has('official') && !has('web')) return 'aus amtlichen Listen';
  if (has('web') && !has('official')) return 'von geprüften Webseiten';
  return 'aus amtlichen Listen und von geprüften Webseiten';
}

export function setupMap(): void {
  kreise.features.forEach((f) => boxes.set(f.properties.ags, L.geoJSON(f).getBounds()));
  computeBreaks();
  kreisLayer = areaLayer(kreise.features, kreisStyle).addTo(map);
  landLayer = areaLayer(laender.features, landStyle).addTo(map);
  hatch = hatchLayer('hatch').addTo(map);
  setupBackground();
  setupPointer();
  const update = () => {
    computeBreaks();
    drawSelection();
    void refresh();
  };
  on('filter', update);
  on('selection', update);
  on('layers', update);
  map.on('moveend', () => {
    void refresh();
    emitView();
  });
}

/** Zoom and position change the legend, not the selection. */
const viewListeners: (() => void)[] = [];
export const onView = (fn: () => void): void => void viewListeners.push(fn);
const emitView = (): void => viewListeners.forEach((fn) => fn());

export async function setupAeds(): Promise<void> {
  aeds = (await loadAeds()).sort((a, b) => +counts(a, 'all') - +counts(b, 'all') || a.avail - b.avail);
  aedPos = Float64Array.from(aeds.flatMap((a) => toWorld(a.lon, a.lat)));
  symbols.repaint();
}
