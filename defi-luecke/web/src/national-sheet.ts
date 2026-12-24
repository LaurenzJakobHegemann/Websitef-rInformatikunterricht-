// Panel as bottom sheet on phones: closed (peek), half or full height; tap or drag the handle.
// On wide screens the same panel is a sidebar and nothing here is active.
import { $ } from './national-format';
import { map, setCovered, wide } from './national-map';

type Height = 'peek' | 'half' | 'full';
const panel = $('panel');
const toggle = $('sheet-toggle');
let height: Height = 'peek';

const total = () => panel.parentElement!.clientHeight;
const peekPx = () => parseFloat(getComputedStyle(panel).getPropertyValue('--peek'));
const pixels = (s: Height): number => ({ peek: peekPx(), half: Math.round(total() * 0.58), full: total() - 8 })[s];

export function setSheet(next: Height): void {
  height = next;
  panel.dataset.sheet = next;
  panel.style.height = wide.matches ? '' : `${pixels(next)}px`;
  toggle.setAttribute('aria-expanded', String(next !== 'peek'));
  // the map ends at the closed sheet; a full sheet counts as half, to keep some map for zooming
  setCovered(wide.matches || next === 'peek' ? 0 : pixels('half') - peekPx());
}
/** Results in the lower half, the map stays visible. */
export const openSheet = (): void => {
  if (height !== 'half') setSheet('half');
};
export const makeRoom = (): void => {
  if (!wide.matches) setSheet('full');
};
export const closeSheet = (): void => setSheet('peek');
/** Title and result in the always visible head; the cross appears when there is something to go back from. */
export function setSheetHead(title: string, result: string, closable: boolean): void {
  $('sheet-title').textContent = title;
  $('sheet-result').textContent = result;
  $('sheet-close').hidden = !closable;
}

/** The big location button is always in reach on phones and part of the settings in the sidebar. */
function placeButton(): void {
  const button = $('btn-locate');
  if (wide.matches) $('controls').append(button);
  else $('sheet-close').after(button);
}

function setupDrag(): void {
  let start: { y: number; h: number } | null = null;
  let moved = false;
  toggle.addEventListener('pointerdown', (e) => {
    if (wide.matches) return;
    start = { y: e.clientY, h: panel.offsetHeight };
    moved = false;
    toggle.setPointerCapture(e.pointerId);
  });
  toggle.addEventListener('pointermove', (e) => {
    if (!start) return;
    const dy = e.clientY - start.y;
    if (Math.abs(dy) > 6) moved = true;
    if (!moved) return;
    panel.classList.add('dragging');
    panel.style.height = `${Math.min(pixels('full'), Math.max(pixels('peek'), start.h - dy))}px`;
  });
  const end = () => {
    if (!start) return;
    panel.classList.remove('dragging');
    if (moved) {
      // next stop in the direction of the drag
      const now = panel.offsetHeight;
      const up = now > start.h;
      const stops: Height[] = ['peek', 'half', 'full'];
      setSheet((up ? stops.find((s) => pixels(s) >= now - 30) : stops.reverse().find((s) => pixels(s) <= now + 30)) ?? height);
    }
    start = null;
  };
  toggle.addEventListener('pointerup', end);
  toggle.addEventListener('pointercancel', end);
  toggle.addEventListener('click', () => {
    if (!moved) setSheet(height === 'peek' ? 'half' : 'peek');
    moved = false;
  });
}

export function setupSheet(): void {
  const layout = () => {
    placeButton();
    setSheet(height);
    map.invalidateSize();
  };
  layout();
  setupDrag();
  wide.addEventListener('change', layout);
  window.addEventListener('resize', () => setSheet(height));
}
