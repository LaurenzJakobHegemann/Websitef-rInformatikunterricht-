// Place names for orientation while the background map is missing (offline, blocked, preview).
import L from 'leaflet';

import type { Area } from './national-data';
import { h } from './national-format';

const layer = L.layerGroup();
const centres = new Map<string, L.LatLng>();
/** Middle of the largest part, so an island does not move the name of its city. */
function centreOf({ geometry: g, properties: { ags } }: Area): L.LatLng {
  if (!centres.has(ags)) {
    const parts = g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
    const boxes = parts.map(([ring]) => L.latLngBounds(ring.map(([lon, lat]): L.LatLngTuple => [lat, lon])));
    const size = (b: L.LatLngBounds) => (b.getEast() - b.getWest()) * (b.getNorth() - b.getSouth());
    centres.set(ags, boxes.reduce((a, b) => (size(b) > size(a) ? b : a)).getCenter());
  }
  return centres.get(ags)!;
}

export const hideNames = (): void => void layer.remove();

/** Names of the largest places in view, as many as fit; next to the marks (suggestions) and controls, not under them. */
export function showNames(map: L.Map, areas: Area[], marks: L.LatLng[]): void {
  layer.clearLayers().addTo(map);
  const frame = L.bounds([0, 0], map.getSize());
  const around = (p: L.Point, dx: number, dy: number) => L.bounds(p.subtract([dx, dy]), p.add([dx, dy]));
  const blocked = marks.map((at) => around(map.latLngToContainerPoint(at), 13, 13));
  const { left, top } = map.getContainer().getBoundingClientRect();
  for (const el of document.querySelectorAll('.map-key, .leaflet-control-zoom')) {
    const r = el.getBoundingClientRect();
    blocked.push(L.bounds([r.left - left, r.top - top], [r.right - left, r.bottom - top]));
  }
  const taken: L.Bounds[] = [];
  for (const a of [...areas].sort((p, q) => q.properties.pop - p.properties.pop)) {
    const name = a.properties.name.replace(/^(Städter|R)egion(alverband)? | \(.*\)$/g, '');
    const centre = map.latLngToContainerPoint(centreOf(a));
    const place = [0, -26, 26]
      .map((dy) => centre.add([0, dy]))
      .find((p) => !blocked.some((b) => b.intersects(around(p, name.length * 3.5, 8))));
    if (!place) continue;
    const box = around(place, name.length * 3.5 + 4, 10);
    if (!frame.contains(box) || taken.some((t) => t.intersects(box))) continue;
    taken.push(around(place, name.length * 3.5 + 32, 36));
    const icon = L.divIcon({ className: 'place', html: h('span', null, name), iconSize: [0, 0] });
    L.marker(map.containerPointToLatLng(place), { icon, pane: 'names', interactive: false, keyboard: false, alt: '' }).addTo(layer);
  }
}
