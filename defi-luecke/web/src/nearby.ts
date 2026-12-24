// "Defis in der Nähe": info-only list of the nearest public AEDs to a chosen point.
// Team decision 2026-12-20 (docs/entscheidungen.md). Not an emergency tool: the data are
// incomplete, access hours are often unknown, distances are estimates. 112 comes first.
import L from 'leaflet';

import { aedSign } from './colors';
import { extLink, fmtDate, fmtHours, fmtInt, h, safeHttpUrl, safeOsmUrl } from './format';
import type { AedProps } from './types';

const WALK_M_PER_MIN = 1.4 * 60; // 1.4 m/s, same placeholder as the pipeline
const N_RESULTS = 3;

export interface AedPoint {
  props: AedProps;
  lat: number;
  lon: number;
}

/** Great-circle distance in metres (haversine, mean Earth radius). */
function haversineM(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const R = 6371008.8;
  const rad = Math.PI / 180;
  const dLat = (lat2 - lat1) * rad;
  const dLon = (lon2 - lon1) * rad;
  const a =
    Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(a)));
}

/** The n public AEDs closest to a point, with the straight-line distance. */
export function nearest<T extends AedPoint>(aeds: T[], lat: number, lon: number, n = N_RESULTS) {
  return aeds
    .filter((a) => a.props.is_public)
    .map((a) => ({ aed: a, straight: haversineM(lat, lon, a.lat, a.lon) }))
    .sort((a, b) => a.straight - b.straight)
    .slice(0, n);
}

function roundM(m: number): string {
  return m < 1000 ? `${fmtInt(Math.round(m / 10) * 10)} m` : `${(m / 1000).toFixed(1).replace('.', ',')} km`;
}

function routeUrl(lat: number, lon: number, to: AedPoint): string {
  const r = `${lat.toFixed(5)},${lon.toFixed(5)};${to.lat.toFixed(5)},${to.lon.toFixed(5)}`;
  return `https://www.openstreetmap.org/directions?engine=fossgis_osrm_foot&route=${encodeURIComponent(r)}`;
}

function accessLine(p: AedProps): string {
  if (p.access_class === '24/7') return 'Laut Eintrag rund um die Uhr zugänglich.';
  return p.access_class === 'restricted'
    ? `Nur zu bestimmten Zeiten zugänglich (${p.opening_hours ? fmtHours(p.opening_hours) : 'siehe Eintrag'}).`
    : 'Zugangszeiten unbekannt. Das Gerät ist eventuell verschlossen.';
}

export interface NearbyOptions {
  map: L.Map;
  getAeds: () => (AedPoint & { marker: L.Marker; listed: boolean })[];
  getDetour: () => number;
  getSnapshot: () => string | null | undefined;
}

export function setupNearby(opts: NearbyOptions): { isPicking: () => boolean } {
  const { map } = opts;
  const btnGeo = document.getElementById('btn-near-geo') as HTMLButtonElement;
  const btnPick = document.getElementById('btn-near-pick') as HTMLButtonElement;
  const out = document.getElementById('near-out') as HTMLElement;
  const own = L.layerGroup().addTo(map);
  let picking = false;

  const setPicking = (on: boolean) => {
    picking = on;
    btnPick.setAttribute('aria-pressed', String(on));
    btnPick.textContent = on ? 'Jetzt auf die Karte tippen …' : 'Punkt auf der Karte wählen';
    map.getContainer().classList.toggle('picking', on);
  };
  const message = (text: string) => out.replaceChildren(h('p', { class: 'hint' }, text));

  const show = (lat: number, lon: number, label: string) => {
    own.clearLayers();
    L.marker([lat, lon], {
      icon: L.divIcon({ className: 'here', iconSize: [18, 18] }),
      alt: label,
      keyboard: false,
      zIndexOffset: 2000,
    })
      .bindTooltip(label, { direction: 'top', offset: [0, -12] })
      .addTo(own);
    const hits = nearest(opts.getAeds(), lat, lon);
    const detour = opts.getDetour();
    if (!hits.length) return message('In den Daten steht kein öffentlich zugänglicher Defi.');

    const list = h('ol', { class: 'near-list' });
    for (const { aed, straight } of hits) {
      const p = aed.props;
      const entry = aed.listed ? safeHttpUrl(p.source_url) : safeOsmUrl(p.osm_url, p.osm_id);
      const source = p.source ?? 'OpenStreetMap';
      const walk = straight * detour;
      const mins = Math.max(1, Math.round(walk / WALK_M_PER_MIN));
      const showBtn = h('button', { type: 'button', class: 'link' }, 'Auf der Karte zeigen');
      showBtn.addEventListener('click', () => {
        map.setView([aed.lat, aed.lon], Math.max(map.getZoom(), 16));
        aed.marker.openPopup();
      });
      list.append(
        h(
          'li',
          null,
          h('p', { class: 'near-dist' }, `ca. ${roundM(walk)}`, h('span', null, ` zu Fuß, etwa ${mins} min`)),
          h('p', { class: 'near-name' }, p.defibrillator_location ?? 'Defi ohne Ortsbeschreibung'),
          h('p', { class: 'near-access' }, aedSign(p.access_class, aed.listed), h('span', null, accessLine(p))),
          h('p', { class: 'hint' }, `Luftlinie ${roundM(straight)} · Quelle: `, entry ? extLink(entry, source) : source),
          h('p', { class: 'near-links' }, showBtn, extLink(routeUrl(lat, lon, aed), 'Fußweg in OpenStreetMap')),
        ),
      );
    }
    out.replaceChildren(
      list,
      h(
        'p',
        { class: 'hint' },
        `Fußweg = Luftlinie × ${String(detour).replace('.', ',')} bei 1,4 m/s, nur eine Schätzung. Nur Geräte, die in den Daten stehen (Stand ${fmtDate(opts.getSnapshot())}). Es kann nähere geben, die fehlen.`,
      ),
    );
  };

  btnGeo.addEventListener('click', () => {
    setPicking(false);
    if (!('geolocation' in navigator)) {
      return message('Dein Browser kann den Standort nicht bestimmen. Wähle einen Punkt auf der Karte.');
    }
    message('Standort wird bestimmt …');
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        map.setView([coords.latitude, coords.longitude], 15);
        show(coords.latitude, coords.longitude, 'Dein Standort');
      },
      () => message('Standort nicht verfügbar (keine Freigabe?). Wähle einen Punkt auf der Karte.'),
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 },
    );
  });
  btnPick.addEventListener('click', () => setPicking(!picking));
  map.on('click', (e: L.LeafletMouseEvent) => {
    if (!picking) return;
    setPicking(false);
    show(e.latlng.lat, e.latlng.lng, 'Gewählter Punkt');
  });
  return { isPicking: () => picking };
}
