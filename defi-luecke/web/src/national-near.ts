// "Defis in deiner Nähe": list of the closest public AEDs, navigation link, live direction.
// Not an emergency tool: 112 comes first, the data are incomplete, distances are estimates.
import L from 'leaflet';

import { BLUE, WHITE } from './brand';
import { meta, type Aed } from './national-data';
import { $, button, fmtDist, fmtPct, h, link, svg } from './national-format';
import { fit, gemeindeAt, goTo, map, publicAeds, select } from './national-map';
import { accessLine, aedFacts, aedName } from './national-popup';
import { infoHead } from './national-panel';
import { closeSheet, openSheet, setSheetHead } from './national-sheet';
import { emit, on, radius, rateOf, state, type Selection } from './national-state';

const COUNT = 10;
const ARRIVED_M = 20;
const WALK_M_PER_MIN = 1.4 * 60; // same walking speed as in the pipeline (config/params.yaml)

interface Hit {
  aed: Aed;
  d: number; // straight line in m
}
const near = {
  lat: 0,
  lon: 0,
  fromGps: false,
  list: [] as Hit[],
  open: -1, // entry with details
  area: null as Selection | null,
  watch: null as number | null,
  heading: null as number | null,
};
const layer = L.layerGroup().addTo(map);
const line = L.svg({ pane: 'outline', padding: 0.5 });

const distance = (a: Aed): number => map.distance([near.lat, near.lon], [a.lat, a.lon]);
const walkMin = (straight: number): number => Math.max(1, Math.round((straight * meta.detour_factor) / WALK_M_PER_MIN));

// ---------------------------------------------------------------- map

function draw(): void {
  layer.clearLayers();
  if (!state.near) return;
  const here: L.LatLngTuple = [near.lat, near.lon];
  const target = near.list[near.open]?.aed;
  if (target) {
    for (const [color, weight, dashArray] of [[WHITE, 7, ''], [BLUE, 3, '7 7']] as const) {
      L.polyline([here, [target.lat, target.lon]], { pane: 'outline', renderer: line, interactive: false, color, weight, dashArray }).addTo(layer);
    }
  }
  L.marker(here, { icon: L.divIcon({ className: 'you', iconSize: [20, 20] }), interactive: false, keyboard: false, alt: '' }).addTo(layer);
  near.list.forEach(({ aed }, i) => {
    const title = `${i + 1}: ${aedName(aed)}`;
    L.marker([aed.lat, aed.lon], {
      icon: L.divIcon({ className: `pin${i === near.open ? ' pin-open' : ''}`, html: String(i + 1), iconSize: [30, 30] }),
      zIndexOffset: i === near.open ? 2000 : 1000 - i,
      title,
      alt: title,
    })
      .on('click', () => toggle(i, true))
      .addTo(layer);
  });
}
function frame(hits: Hit[]): void {
  fit(L.latLngBounds([[near.lat, near.lon], ...hits.map(({ aed }): L.LatLngTuple => [aed.lat, aed.lon])]).pad(0.15), 17);
}

// ---------------------------------------------------------------- list

function navigation(a: Aed) {
  const to = `${a.lat.toFixed(6)},${a.lon.toFixed(6)}`;
  const from = `${near.lat.toFixed(6)},${near.lon.toFixed(6)}`;
  return {
    google: `https://www.google.com/maps/dir/?api=1&origin=${from}&destination=${to}&travelmode=walking`,
    apple: `https://maps.apple.com/?saddr=${from}&daddr=${to}&dirflg=w`,
    osm: `https://www.openstreetmap.org/directions?engine=fossgis_osrm_foot&route=${encodeURIComponent(`${from};${to}`)}`,
  };
}
const isApple = (): boolean => /iPhone|iPad|iPod|Macintosh/.test(navigator.userAgent) && 'ontouchend' in document;

function details(a: Aed): HTMLElement {
  const nav = navigation(a);
  const app = isApple() ? 'Apple Karten' : 'Google Maps';
  const go = link(isApple() ? nav.apple : nav.google, 'Navigation starten');
  go.className = 'btn near-go';
  go.append(' ', h('small', null, `mit ${app}, zu Fuß`));
  const live = h('div', { id: 'live', class: 'live' });
  live.hidden = near.watch === null;
  return h(
    'div',
    { class: 'near-details' },
    go,
    a.avail === 2
      ? null
      : h('p', { class: 'callout' }, a.avail === 1 ? 'Nur zu bestimmten Zeiten zugänglich. Prüfe die Zeiten unten.' : 'Ob und wann du hineinkommst, ist nicht bekannt.'),
    h(
      'div',
      { class: 'near-actions' },
      button('btn btn-secondary', () => void toggleLive(), near.watch === null ? 'Richtung live zeigen' : 'Live-Richtung beenden'),
      button('btn btn-secondary', () => {
        closeSheet();
        goTo(a.lat, a.lon, 18);
      }, 'Auf der Karte'),
    ),
    live,
    aedFacts(a),
    h('p', { class: 'note' }, 'Andere Karten-App: ', link(nav.google, 'Google Maps'), ', ', link(nav.apple, 'Apple Karten'), ', ', link(nav.osm, 'OpenStreetMap')),
  );
}

function item({ aed, d }: Hit, i: number): HTMLElement {
  const open = i === near.open;
  const head = button(
    'near-item',
    () => toggle(i, false),
    h('span', { class: 'pin' }, String(i + 1)),
    h('span', { class: 'near-main' }, h('b', null, aedName(aed)), accessLine(aed)),
    h('span', { class: 'near-dist' }, h('b', null, fmtDist(d)), h('small', null, `etwa ${walkMin(d)} min`)),
  );
  head.setAttribute('aria-expanded', String(open));
  return h('li', open ? { class: 'open' } : null, head, open && details(aed));
}

const TITLE = 'Defis in deiner Nähe';
/** Back to the area that was shown before. */
export const close = (): void => void select(state.selected, false);

function render(): void {
  const { area } = near;
  const call = h('a', { href: 'tel:112' }, 'Notruf 112');
  $('info').replaceChildren(
    h('div', { class: 'near-112' }, call, h('p', null, 'Im Notfall zuerst anrufen und mit der Herzdruckmassage beginnen. Eine zweite Person holt den Defi.')),
    infoHead('Liste schließen', close, TITLE),
    h('p', { class: 'note' }, `Entfernung als Luftlinie ab ${near.fromGps ? 'deinem Standort' : 'dem gewählten Ort'}, Gehzeit geschätzt. Es kann weitere Defis geben, die hier fehlen.`),
    near.list.length ? h('ol', { class: 'near-list' }, ...near.list.map(item)) : h('p', null, 'In den Daten ist kein öffentlicher Defi eingetragen.'),
    ...(area ? [button('near-area', () => void select(area), `Wie gut ist ${area.p.name} versorgt? `, h('b', null, `${fmtPct(rateOf(area.p))} mit Defi in ${radius()} m`))] : []),
    h('p', { class: 'note' }, 'Fehlt ein Defi? ', link('melden.html', 'So trägst du ihn ein')),
  );
  if (near.watch !== null) updateLive();
}

/** Open or close the details of one entry. */
function toggle(i: number, fromMap: boolean): void {
  near.open = near.open === i && !fromMap ? -1 : i;
  if (near.watch !== null) stopLive();
  draw();
  render();
  openSheet();
  if (near.open < 0) return;
  frame([near.list[i]]);
  const head = document.querySelectorAll<HTMLElement>('.near-item')[i];
  head.scrollIntoView({ block: 'start' });
  if (!fromMap) head.focus({ preventScroll: true });
}

async function show(lat: number, lon: number, fromGps: boolean): Promise<void> {
  stopLive();
  const cos = Math.cos((lat * Math.PI) / 180);
  Object.assign(near, { lat, lon, fromGps, open: -1, area: null });
  // cheap planar order for all AEDs, exact distance for the closest ones
  near.list = publicAeds()
    .map((aed) => ({ aed, d: ((aed.lon - lon) * cos) ** 2 + (aed.lat - lat) ** 2 }))
    .sort((a, b) => a.d - b.d)
    .slice(0, COUNT * 2)
    .map(({ aed }) => ({ aed, d: distance(aed) }))
    .sort((a, b) => a.d - b.d)
    .slice(0, COUNT);
  map.closePopup();
  state.near = true;
  emit('selection');
  openSheet();
  $('panel-body').scrollTop = 0;
  frame(near.list.slice(0, 3));
  near.area = await gemeindeAt(lat, lon);
  if (state.near && near.area) render();
}

// ---------------------------------------------------------------- live direction (GPS + compass, straight line)

const COMPASS = ['Norden', 'Nordosten', 'Osten', 'Südosten', 'Süden', 'Südwesten', 'Westen', 'Nordwesten'];

function bearing(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const rad = Math.PI / 180;
  const y = Math.sin((lon2 - lon1) * rad) * Math.cos(lat2 * rad);
  const x = Math.cos(lat1 * rad) * Math.sin(lat2 * rad) - Math.sin(lat1 * rad) * Math.cos(lat2 * rad) * Math.cos((lon2 - lon1) * rad);
  return (Math.atan2(y, x) / rad + 360) % 360;
}

function onOrientation(e: DeviceOrientationEvent): void {
  const ios = (e as DeviceOrientationEvent & { webkitCompassHeading?: number }).webkitCompassHeading;
  if (typeof ios === 'number') near.heading = ios;
  else if (e.absolute && e.alpha !== null) near.heading = (360 - e.alpha) % 360;
  updateLive();
}

async function toggleLive(): Promise<void> {
  if (near.watch !== null) {
    stopLive();
    render();
    return;
  }
  if (!('geolocation' in navigator)) return;
  const orientation = window.DeviceOrientationEvent as unknown as { requestPermission?: () => Promise<string> } | undefined;
  await orientation?.requestPermission?.().catch(() => 'denied'); // iOS asks; without compass the arrow is relative to north
  window.addEventListener('deviceorientationabsolute', onOrientation as EventListener);
  window.addEventListener('deviceorientation', onOrientation);
  near.watch = navigator.geolocation.watchPosition(
    ({ coords }) => {
      Object.assign(near, { lat: coords.latitude, lon: coords.longitude, fromGps: true });
      near.list.forEach((x) => (x.d = distance(x.aed)));
      draw();
      updateLive();
      map.panTo([near.lat, near.lon]);
    },
    () => {
      stopLive();
      render();
      const el = $('live');
      el.hidden = false;
      el.replaceChildren(h('p', null, 'Die Live-Richtung braucht deinen Standort. Bitte erlaube ihn im Browser.'));
    },
    { enableHighAccuracy: true, maximumAge: 2000, timeout: 20000 },
  );
  render();
}

function stopLive(): void {
  if (near.watch !== null) navigator.geolocation.clearWatch(near.watch);
  near.watch = null;
  near.heading = null;
  window.removeEventListener('deviceorientationabsolute', onOrientation as EventListener);
  window.removeEventListener('deviceorientation', onOrientation);
}

function updateLive(): void {
  const el = document.getElementById('live');
  const target = near.list[near.open];
  if (!el || !target || near.watch === null) return;
  const { aed, d } = target;
  if (d <= ARRIVED_M) {
    el.replaceChildren(h('p', null, h('b', null, 'Du bist da. '), `Laut Eintrag: ${aedName(aed)}`));
    return;
  }
  const b = bearing(near.lat, near.lon, aed.lat, aed.lon);
  const arrow = svg('<svg viewBox="0 0 64 64"><path d="M32 4 54 58 32 46 10 58z" fill="currentColor"/></svg>', 'arrow');
  arrow.style.transform = `rotate(${Math.round(b - (near.heading ?? 0))}deg)`;
  el.replaceChildren(
    arrow,
    h(
      'p',
      null,
      h('b', { class: 'big' }, fmtDist(d)),
      ` Luftlinie nach ${COMPASS[Math.round(b / 45) % 8]}`,
      h('small', null, near.heading === null ? 'Kein Kompass: Oben am Pfeil ist Norden. ' : 'Der Pfeil zeigt zum Defi. ', 'Der echte Weg kann länger sein.'),
    ),
  );
}

// ---------------------------------------------------------------- start

function problem(text: string): void {
  document.querySelector('.locate-problem')?.remove();
  const pick = matchMedia('(pointer: coarse)').matches ? 'Drücke stattdessen lange' : 'Klicke stattdessen mit der rechten Maustaste';
  const p = h('p', { class: 'callout locate-problem', role: 'alert' }, `${text} ${pick} auf die Karte, um einen Ort zu wählen.`);
  $('info').before(p);
  openSheet();
  p.scrollIntoView({ block: 'nearest' });
}

export function setupNear(): void {
  const btn = $<HTMLButtonElement>('btn-locate');
  btn.addEventListener('click', () => {
    document.querySelector('.locate-problem')?.remove();
    if (!('geolocation' in navigator)) return problem('Dein Browser kann den Standort nicht bestimmen.');
    btn.disabled = true;
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        btn.disabled = false;
        void show(coords.latitude, coords.longitude, true);
      },
      (e) => {
        btn.disabled = false;
        problem(e.code === e.PERMISSION_DENIED ? 'Der Zugriff auf den Standort ist nicht erlaubt.' : 'Der Standort ließ sich nicht bestimmen.');
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 },
    );
  });
  map.on('contextmenu', (e) => void show(e.latlng.lat, e.latlng.lng, false));
  on('selection', () => {
    document.body.classList.toggle('near-mode', state.near);
    draw();
    if (!state.near) return stopLive();
    render();
    const [first] = near.list;
    setSheetHead(TITLE, first ? `Der nächste: etwa ${walkMin(first.d)} min zu Fuß` : '', true);
  });
}
