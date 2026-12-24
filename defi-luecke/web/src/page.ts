// Text pages (melden.html, methodik.html): shared frame, typography and values from data/de/meta.json.
import './style.css';
import './shell';
import { DATA_BASE } from './config';
import { loadJson } from './data';
import { fmtDate } from './format';
import type { Meta as MapMeta, Source as MapSource } from './national-data';

export interface Source extends MapSource {
  area: string;
  n_raw: number;
  n_after_dedupe: number;
  n_hours_filled: number;
  license: string;
  count_in_coverage: true | 'verified' | false;
}
export interface Meta extends Omit<MapMeta, 'sources' | 'risk' | 'totals'> {
  census_date: string;
  census_attribution: string;
  boundaries: string;
  totals: MapMeta['totals'] & { cells: number };
  hints: { n: number; districts: number };
  risk: { url: string; url_sterbefaelle: string; klassen: Record<string, number> };
  sources: Source[];
}

/** Write a value into every element with this data-n key. */
export function fill(values: Record<string, string>): void {
  for (const el of document.querySelectorAll<HTMLElement>('[data-n]')) {
    const text = values[el.dataset.n!];
    if (text !== undefined) el.textContent = text;
  }
}

export const meta = loadJson<Meta>(`${DATA_BASE}de/meta.json`);
meta.then(
  (m) => {
    fill({ date: fmtDate(m.sources.find((s) => s.kind === 'osm')?.snapshot) });
    // sentences that only make sense with a value stay hidden until it is there
    for (const el of document.querySelectorAll<HTMLElement>('[data-live]')) el.hidden = false;
  },
  (e: unknown) => console.error(e),
);
