// Colours and map signs of the district page and the text pages. The colour values live in
// brand.ts, the meaning of every sign in docs/design/README.md, the drawing in style.css.
import { aedSvg, COVERAGE, NO_DATA } from './brand';
import { h } from './format';
import type { AccessClass } from './types';

/** Upper bounds of the five classes. Fixed, so a colour means the same for every distance and view. */
const BREAKS = [0.2, 0.4, 0.6, 0.8, 1] as const;

export function colorFor(rate: number | null | undefined): string {
  if (rate === null || rate === undefined || !Number.isFinite(rate)) return NO_DATA;
  const i = BREAKS.findIndex((b) => rate <= b + 1e-9);
  return COVERAGE[i === -1 ? COVERAGE.length - 1 : i];
}

const AVAIL = { unknown: 0, restricted: 1, '24/7': 2 } as const;

/** Navy disc, filled by opening hours; a second thin ring marks devices from an official list. */
export function aedSign(access: AccessClass, listed = false): HTMLElement {
  const el = h('span', { class: `sign sign-aed${listed ? ' listed' : ''}`, 'aria-hidden': 'true' });
  el.innerHTML = aedSvg(AVAIL[access]); // constant markup from brand.ts, never data
  return el;
}

/** White square with orange edge: people live here, but no AED within the distance. */
export const gapSign = (): HTMLElement => h('span', { class: 'sign sign-gap', 'aria-hidden': 'true' });

/** Orange square with white edge and navy number: suggested new place. */
export const recSign = (n: number | string): HTMLElement =>
  h('span', { class: 'sign sign-rec', 'aria-hidden': 'true' }, String(n));
