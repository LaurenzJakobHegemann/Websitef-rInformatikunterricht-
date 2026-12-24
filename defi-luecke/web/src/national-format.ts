// Numbers, sentences and small DOM helpers of the Germany map.
import { fmtInt, fmtPct, h } from './format';

export { fmtDate, fmtInt, fmtPct, h } from './format';

/** Rounded distance: "230 m", "1,4 km". */
export const fmtDist = (m: number): string =>
  m < 1000 ? `${fmtInt(Math.round(m / 10) * 10)} m` : `${(m / 1000).toFixed(1).replace('.', ',')} km`;

/** Share as a picture: 0.082 -> "8 von 100", 0.0031 -> "3 von 1.000". */
export function outOf(rate: number): string {
  if (rate === 0) return 'keiner von 100';
  if (rate >= 0.0125 && rate < 0.0175) return '1 bis 2 von 100';
  if (rate >= 0.0095) return `${Math.round(rate * 100)} von 100`;
  return rate >= 0.00095 ? `${Math.round(rate * 1000)} von 1.000` : 'weniger als 1 von 1.000';
}

/** "13,0 %" in a span that never wraps. */
export const pct = (v: number | null): HTMLElement => h('span', { class: 'num' }, fmtPct(v));

export const plural = (n: number, one: string, many: string): string => `${fmtInt(n)} ${n === 1 ? one : many}`;

export function button(cls: string, onClick: () => void, ...content: (Node | string | null)[]): HTMLButtonElement {
  const b = h('button', { type: 'button', class: cls }, ...content);
  b.addEventListener('click', onClick);
  return b;
}

export const link = (href: string, text: string): HTMLAnchorElement =>
  /^https?:/.test(href)
    ? h('a', { href, target: '_blank', rel: 'noopener noreferrer' }, text)
    : h('a', { href }, text);

/** Constant markup (our own SVG symbols), never data. */
export function svg(markup: string, cls = 'sym'): HTMLElement {
  const el = h('span', { class: cls, 'aria-hidden': 'true' });
  el.innerHTML = markup;
  return el;
}

export const $ = <T extends HTMLElement = HTMLElement>(id: string): T => document.getElementById(id) as T;
export const reducedMotion = (): boolean => matchMedia('(prefers-reduced-motion: reduce)').matches;
