// Known AEDs without a usable location (config/hinweise.yaml): hatched districts and lists.
// They are shown so the reader knows the map is incomplete there; no number counts them.
import L from 'leaflet';

import { hints, kreise, type AreaProps, type Hint } from './national-data';
import { button, h, link, plural } from './national-format';

const hatched = () => kreise.features.filter((f) => f.properties.hints);

/** Fine navy hatching (pattern #hatch in index.html) in its own SVG pane; clicks pass through. */
export function hatchLayer(pane: string): L.GeoJSON {
  return L.geoJSON(hatched(), {
    interactive: false,
    style: {
      renderer: L.svg({ pane, padding: 0.5 }),
      pane,
      color: '#10263b',
      weight: 1,
      opacity: 0.8,
      fillColor: 'url(#hatch)',
      fillOpacity: 0.55,
    } as L.PathOptions,
  });
}

/** Is a hatched district in the visible part of the map? (for the legend) */
export const hatchInView = (view: L.LatLngBounds, boxes: Map<string, L.LatLngBounds>): boolean =>
  hatched().some((f) => boxes.get(f.properties.ags)!.intersects(view));

const NO_COUNT = 'Diese Defis zählen in keiner Zahl mit, weil ihr genauer Standort fehlt.';

function entry(x: Hint): HTMLElement {
  const host = new URL(x.quelle).hostname.replace(/^www\./, '');
  return h(
    'li',
    null,
    h('b', null, x.ort),
    h('span', null, `${x.was}${x.anzahl && x.anzahl > 1 ? ` (${x.anzahl} Geräte)` : ''}`),
    h('span', { class: 'tags' }, h('span', { class: 'tag' }, x.status), h('span', { class: 'tag tag-line' }, x.geprueft ? 'Quelle gelesen' : 'nur Suchtreffer')),
    h('span', { class: 'note' }, `Warum ohne Standort: ${x.grund}. Quelle: `, link(x.quelle, host)),
  );
}

/** Section in the details of a district. */
export function hintSection(ags: string): HTMLElement | null {
  const list = hints.filter((x) => x.ags === ags);
  if (!list.length) return null;
  return h(
    'section',
    { class: 'hints' },
    h('h3', null, 'Weitere Defis, Standort unbekannt'),
    h('p', null, NO_COUNT),
    h('ul', null, ...list.map(entry)),
  );
}

/** Collapsible list of all hints by district for the overview. */
export function hintOverview(open: (p: AreaProps) => void): HTMLElement | null {
  const areas = hatched().map((f) => f.properties);
  if (!areas.length) return null;
  return h(
    'details',
    { class: 'hints' },
    h('summary', null, `Defis ohne bekannten Standort: ${plural(hints.length, 'Hinweis', 'Hinweise')} in ${plural(areas.length, 'Kreis', 'Kreisen')}`),
    h('p', null, `Auf der Karte sind diese Kreise schraffiert. ${NO_COUNT}`),
    ...areas
      .sort((a, b) => a.name.localeCompare(b.name, 'de'))
      .map((p) =>
        h(
          'div',
          null,
          h('h4', null, button('link', () => open(p), p.name)),
          h('ul', null, ...hints.filter((x) => x.ags === p.ags).map(entry)),
        ),
      ),
  );
}
