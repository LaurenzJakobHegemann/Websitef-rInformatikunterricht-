// Small geometry helpers for the areas of the Germany map (GeoJSON, longitude and latitude).
import type { Area } from './national-data';

type Ring = GeoJSON.Position[];
const ringsOf = ({ geometry: g }: Area): Ring[] => (g.type === 'Polygon' ? g.coordinates : g.coordinates.flat());

/** Even-odd rule over all rings, so holes and separate parts need no special treatment. */
export function contains(area: Area, lon: number, lat: number): boolean {
  let inside = false;
  for (const ring of ringsOf(area)) {
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, yi] = ring[i];
      const [xj, yj] = ring[j];
      if (yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
    }
  }
  return inside;
}

/** Common outline of neighbouring areas: edges used in both directions are inner borders and drop out.
 *  Works because the pipeline simplifies all municipalities of a state together (shared points stay equal). */
export function outlineOf(areas: Area[]): Ring[] {
  const next = new Map<string, Set<string>>();
  const drop = (from: string, to: string): boolean => {
    const targets = next.get(from);
    if (!targets?.delete(to)) return false;
    if (!targets.size) next.delete(from);
    return true;
  };
  for (const ring of areas.flatMap(ringsOf)) {
    const keys = ring.map((p) => p.join());
    for (let i = 1; i < keys.length; i++) {
      if (drop(keys[i], keys[i - 1])) continue;
      const targets = next.get(keys[i - 1]);
      if (targets) targets.add(keys[i]);
      else next.set(keys[i - 1], new Set([keys[i]]));
    }
  }
  const rings: Ring[] = [];
  while (next.size) {
    const [start] = next.keys();
    const ring = [start];
    for (let at = start, targets = next.get(at); targets; targets = next.get(at)) {
      const [to] = targets;
      drop(at, to);
      ring.push(to);
      at = to;
      if (to === start) break;
    }
    rings.push(ring.map((key) => key.split(',').map(Number)));
  }
  return rings;
}
