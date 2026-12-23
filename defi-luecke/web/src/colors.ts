// 5 classes from red (low coverage) over yellow to green (high coverage), ColorBrewer RdYlGn.
// Team feedback 2026-12-20: green should mean "good". Red and green also differ in lightness
// and every class has a numeric label in the legend, so the map stays readable with
// red-green colour vision deficiency (docs/entscheidungen.md).
export const SCALE = ['#a50026', '#f46d43', '#fee08b', '#a6d96a', '#1a9850'] as const;
export const NO_DATA = '#bdbdbd';

export interface Classes {
  /** upper bounds (fractions) of each class, last = max */
  breaks: number[];
  max: number;
}

/** Equal-width classes from 0 to the data maximum rounded up to the next 10 %. */
export function makeClasses(rates: number[]): Classes {
  const top = Math.max(0.1, ...rates.filter((r) => Number.isFinite(r)));
  const max = Math.min(1, Math.ceil(top * 10 - 1e-9) / 10);
  const step = max / SCALE.length;
  return { breaks: SCALE.map((_, i) => step * (i + 1)), max };
}

export function colorFor(rate: number | null | undefined, c: Classes): string {
  if (rate === null || rate === undefined || !Number.isFinite(rate)) return NO_DATA;
  const i = c.breaks.findIndex((b) => rate <= b + 1e-12);
  return SCALE[i === -1 ? SCALE.length - 1 : i];
}
