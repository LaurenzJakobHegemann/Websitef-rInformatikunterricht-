// "Defis in der Nähe": info-only list of the nearest public AEDs to a chosen point.
// Team decision 2026-12-20 (docs/entscheidungen.md). Not an emergency tool: the data are
// incomplete, access hours are often unknown, distances are estimates. 112 comes first.
import L from 'leaflet';

import { ACCESS_LABEL, fmtDate, fmtInt, h, safeOsmUrl } from './format';
import type { AedProps } from './types';

const WALK_M_PER_MIN = 1.4 * 60; // 1.4 m/s, same placeholder as the pipeline
const N_RESULTS = 3;

export interface NearbyAed {
  props: AedProps;
  lat: number;
  lon: number;
  straight_m: number;
}

/** Great-circle distance in metres (haversine, mean Earth radius). */
export function haversineM(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const R = 6371008.8;
  const rad = Math.PI / 180;
  const dLat = (lat2 - lat1) * rad;
  const dLon = (lon2 - lon1) * rad;
  const a =
    Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(a)));
}

export function nearest(
  aeds: { props: AedProps; lat: number; lon: number }[],
  lat: number,
  lon: number,
  n = N_RESULTS,
): NearbyAed[] {
  return aeds
    .filter((a) => a.props.is_public)
    .map((a) => ({ ...a, straight_m: haversineM(lat, lon, a.lat, a.lon) }))
    .sort((a, b) => a.straight_m - b.straight_m)
    .slice(0, n);
}

function roundM(m: number): string {
  return m < 1000 ? `${fmtInt(Math.round(m / 10) * 10)} m` : `${(m / 1000).toFixed(1).replace('.', ',')} km`;
}

function routeUrl(fromLat: number, fromLon: number, to: NearbyAed): string {
  const r = `${fromLat.toFixed(5)},${fromLon.toFixed(5)};${to.lat.toFixed(5)},${to.lon.toFixed(5)}`;
  return `https://www.openstreetmap.org/directions?engine=fossgis_osrm_foot&route=${encodeURIComponent(r)}`;
}

export interface NearbyOptions {
  map: L.Map;
  getAeds: () => { props: AedProps; lat: number; lon: number; marker: L.Marker }[];
  getDetour: () => number;
  getSnapshot: () => string | null | undefined;
}

export function setupNearby(opts: NearbyOptions): { isPicking: () => boolean } {
  const btnGeo = document.getElementById('btn-near-geo') as HTMLButtonElement;
  const btnPick = document.getElementById('btn-near-pick') as HTMLButtonElement;
  const out = document.getElementById('near-out') as HTMLElement;
  const layer = L.layerGroup().addTo(opts.map);
  let picking = false;

  const setPicking = (on: boolean) => {
    picking = on;
    btnPick.setAttribute('aria-pressed', String(on));
    btnPick.textContent = on ? 'Jetzt auf die Karte tippen …' : 'Punkt auf der Karte wählen';
    opts.map.getContainer().classList.toggle('picking', on);
  };

  const show = (lat: number, lon: number, label: string) => {
    layer.clearLayers();
    L.circleMarker([lat, lon], {
      radius: 8,
      color: '#000',
      weight: 2,
      fillColor: '#2b7bff',
      fillOpacity: 0.9,
    })
      .bindTooltip(label)
      .addTo(layer);
    const all = opts.getAeds();
    const hits = nearest(all, lat, lon);
    const detour = opts.getDetour();
    out.replaceChildren();
    if (!hits.length) {
      out.append(h('p', null, 'Keine öffentlich eingetragenen Defis in den Daten gefunden.'));
      return;
    }
    const ol = h('ol', { class: 'near-list' });
    for (const a of hits) {
      const walk = a.straight_m * detour;
      const mins = Math.max(1, Math.round(walk / WALK_M_PER_MIN));
      const p = a.props;
      const warn =
        p.access_class === '24/7'
          ? null
          : h(
              'p',
              { class: 'near-warn' },
              p.access_class === 'restricted'
                ? `Nur zu bestimmten Zeiten zugänglich (${p.opening_hours ?? 'Zeiten siehe OSM'}).`
                : 'Zugangszeiten unbekannt – das Gerät ist eventuell verschlossen.',
            );
      const showBtn = h('button', { type: 'button', class: 'btn-small' }, 'Auf Karte zeigen');
      showBtn.addEventListener('click', () => {
        const m = all.find((x) => x.props === p)?.marker;
        opts.map.setView([a.lat, a.lon], Math.max(opts.map.getZoom(), 16));
        m?.openPopup();
      });
      const links: (Node | null)[] = [
        showBtn,
        h(
          'a',
          { href: routeUrl(lat, lon, a), target: '_blank', rel: 'noopener noreferrer', class: 'btn-small' },
          'Fußweg in OpenStreetMap',
        ),
      ];
      if (p.osm_url) {
        links.push(
          h(
            'a',
            { href: safeOsmUrl(p.osm_url, p.osm_id), target: '_blank', rel: 'noopener noreferrer', class: 'btn-small' },
            'Eintrag',
          ),
        );
      }
      ol.append(
        h(
          'li',
          null,
          h('strong', null, p.defibrillator_location ?? 'Defibrillator (ohne Ortsbeschreibung)'),
          h(
            'p',
            null,
            `Luftlinie ${roundM(a.straight_m)} · geschätzt ca. ${roundM(walk)} Fußweg, ca. ${mins} min · Zugang: ${ACCESS_LABEL[p.access_class] ?? p.access_class}`,
            p.source && p.source !== 'OpenStreetMap' ? ` · Quelle: ${p.source}` : '',
          ),
          warn,
          h('div', { class: 'near-links' }, ...links),
        ),
      );
    }
    out.append(
      ol,
      h(
        'p',
        { class: 'hint' },
        `Fußweg = Luftlinie × ${String(detour).replace('.', ',')} bei 1,4 m/s, nur eine Schätzung. Nur Geräte, die in den Daten stehen (Stand ${fmtDate(opts.getSnapshot())}); es kann nähere geben, die fehlen.`,
      ),
    );
  };

  btnGeo.addEventListener('click', () => {
    setPicking(false);
    if (!('geolocation' in navigator)) {
      out.replaceChildren(h('p', null, 'Dein Browser kann den Standort nicht bestimmen. Wähle einen Punkt auf der Karte.'));
      return;
    }
    out.replaceChildren(h('p', { class: 'hint' }, 'Standort wird bestimmt …'));
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const { latitude, longitude } = pos.coords;
        opts.map.setView([latitude, longitude], 15);
        show(latitude, longitude, 'Dein Standort');
      },
      () => out.replaceChildren(h('p', null, 'Standort nicht verfügbar (keine Freigabe?). Wähle einen Punkt auf der Karte.')),
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 },
    );
  });
  btnPick.addEventListener('click', () => setPicking(!picking));
  opts.map.on('click', (e: L.LeafletMouseEvent) => {
    if (!picking) return;
    setPicking(false);
    show(e.latlng.lat, e.latlng.lng, 'Gewählter Punkt');
  });
  return { isPicking: () => picking };
}
