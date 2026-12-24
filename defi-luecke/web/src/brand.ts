// Brand colours for canvas and SVG drawing (same values as tokens.css and pipeline/brand.py).
// Orange always means "something is missing here"; red is only for the 112 notice.
export const NAVY = '#10263b';
export const BLUE = '#14507f';
export const LIGHT = '#e4edf4';
export const ORANGE = '#f26a1b';
export const WHITE = '#ffffff';

/** Distance to the next AED, close to far: ≤ 100, 200, 300, 500 m. */
export const NEAR = ['#14507f', '#3d7eb0', '#7aa9cc', '#b5cfe3'] as const;
export const NEAR_BREAKS_M = [100, 200, 300, 500] as const;
/** Beyond 500 m, light to full orange: ≤ 1, 2, 5 km, farther (1 km squares). */
export const FAR = ['#fde0cd', '#fabf98', '#f69254', '#f26a1b'] as const;
export const FAR_BREAKS_M = [1000, 2000, 5000] as const;

/** Share of people reached, low (gap) to high (covered). Readable with red-green blindness. */
export const COVERAGE = ['#f26a1b', '#f7b083', '#dce7f0', '#7aa9cc', '#14507f'] as const;
export const NO_DATA = '#c9d2da';

/** AED symbol by availability (0 unknown, 1 restricted, 2 = 24/7): how full the navy disc is. */
export const AED_FILL = [0, 0.5, 1] as const;

/** AED symbol for lists and legends: navy disc, filled fully, half (left) or not at all. */
export function aedSvg(avail: 0 | 1 | 2): string {
  const fill = AED_FILL[avail];
  const half = fill === 0.5 ? `<path d="M10 2a8 8 0 0 0 0 16z" fill="${NAVY}"/>` : '';
  return `<svg class="aed" viewBox="0 0 20 20" aria-hidden="true" focusable="false"><circle cx="10" cy="10" r="8" fill="${fill === 1 ? NAVY : WHITE}" stroke="${NAVY}" stroke-width="2.4"/>${half}</svg>`;
}

/** Logo heart as inline SVG (row, column on a 5 x 5 grid; one orange cell is missing). */
export function heartSvg(color: string = NAVY, missing: string = ORANGE): string {
  const rows = [[1, 3], [0, 1, 2, 3, 4], [0, 1, 2, 3, 4], [1, 2, 3], [2]];
  const cells = rows.flatMap((cols, r) =>
    cols.map((c) => {
      const fill = r === 1 && c === 3 ? missing : color;
      return `<rect x="${c * 20}" y="${r * 20}" width="18" height="18" fill="${fill}"/>`;
    }),
  );
  return `<svg viewBox="0 0 98 98" aria-hidden="true" focusable="false">${cells.join('')}</svg>`;
}
