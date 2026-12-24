// Data of the Germany map (written by pipeline/national.py): types, loading, caches.
import { CellSet, type CellFile } from './cells';
import { DATA_BASE } from './config';

/** The three views of the page; the data hold more scenarios (used as numbers in the text). */
export type View = 'all' | 'night_strict' | 'risk';
type Scenario = View | 'night_optimistic' | 'all_sources';
export type Level = 'land' | 'kreis' | 'gemeinde';

export interface Rec {
  rank: number;
  lon: number;
  lat: number;
  label: string;
  added: number; // people reached in addition
  rate: number; // share of the district after this and all earlier suggestions
}
export interface AreaProps {
  ags: string;
  name: string;
  type: string;
  pop: number;
  cov: Record<Scenario, (number | null)[]>;
  med: Record<Scenario, number | null>;
  aeds: Record<Exclude<Scenario, 'risk'>, number>;
  per10k: number | null;
  osm: number; // AEDs of "all" that come from OpenStreetMap
  cases: number; // estimated resuscitations outside hospitals per year (approximation, see Meta.risk)
  recs?: Rec[]; // districts only
  recs_risk?: Rec[];
  hints?: number;
}
export type Area = GeoJSON.Feature<GeoJSON.Polygon | GeoJSON.MultiPolygon, AreaProps>;
export type Areas = GeoJSON.FeatureCollection<GeoJSON.Polygon | GeoJSON.MultiPolygon, AreaProps>;

export interface Source {
  name: string;
  kind: 'osm' | 'official' | 'web';
  url: string | null;
  snapshot: string | null;
}
export interface Meta {
  radii_m: number[];
  detour_factor: number;
  recommendation: { radius_m: number; k: number };
  risk: { quelle: string; url: string }; // source of the age weights behind "risk" and "cases"
  totals: AreaProps;
  sources: Source[];
}

export type Avail = 0 | 1 | 2; // unknown, restricted, 24/7
export interface Aed {
  lon: number;
  lat: number;
  source: Source;
  flags: number; // bit 0 counts by day, bit 1 at night (24/7), bit 3 public
  avail: Avail;
  location: string | null;
  hours: string | null;
  access: string | null;
  id: string | null;
  operator: string | null;
  indoor: string | null;
}
type AedRow = [number, number, number, number, Avail, ...(string | null)[]];

/** 1 km squares of one state: centre, inhabitants, median distance per scenario. */
export interface Grid {
  scale: number;
  lon: number[];
  lat: number[];
  all: number[];
  night_strict: number[];
}

export interface Hint {
  ags: string;
  kreis: string;
  ort: string;
  was: string;
  anzahl: number | null;
  status: 'vorhanden' | 'angekündigt' | 'geplant';
  grund: string;
  quelle: string;
  geprueft: boolean;
}

async function getJson<T>(path: string): Promise<T> {
  const r = await fetch(`${DATA_BASE}de/${path}`);
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return (await r.json()) as T;
}

/** Load once per key; a failed request can be repeated. */
function cached<T>(load: (key: string) => Promise<T>): (key: string) => Promise<T> {
  const store = new Map<string, Promise<T>>();
  return (key) => {
    let p = store.get(key);
    if (!p) {
      p = load(key);
      store.set(key, p);
      p.catch(() => store.delete(key));
    }
    return p;
  };
}

export let meta: Meta;
export let laender: Areas;
export let kreise: Areas;
export let hints: Hint[] = [];

export async function loadBase(): Promise<void> {
  [meta, laender, kreise, hints] = await Promise.all([
    getJson<Meta>('meta.json'),
    getJson<Areas>('laender.geojson'),
    getJson<Areas>('kreise.geojson'),
    getJson<Hint[]>('hinweise.json'),
  ]);
}

/** Public AEDs of all sources (after loadBase). */
export async function loadAeds(): Promise<Aed[]> {
  const { rows } = await getJson<{ rows: AedRow[] }>('aeds.json');
  return rows
    .filter((r) => (r[3] >> 3) & 1)
    .map(([lon, lat, src, flags, avail, location, hours, access, id, operator, indoor]) => ({
      lon, lat, source: meta.sources[src], flags, avail, location, hours, access, id, operator, indoor,
    }));
}

/** Does the AED count in this view? */
export const counts = (a: Aed, view: View): boolean => !!((a.flags >> (view === 'night_strict' ? 1 : 0)) & 1);

export const loadGemeinden = cached((land) => getJson<Areas>(`gemeinden/${land}.geojson`));
export const loadGrid = cached((land) => getJson<Grid>(`grid/${land}.json`));
export const loadCells = cached(async (ags) => new CellSet(await getJson<CellFile>(`zellen/${ags}.json`)));

export const kreisOf = (ags: string): AreaProps | undefined =>
  kreise.features.find((f) => f.properties.ags === ags.slice(0, 5))?.properties;
