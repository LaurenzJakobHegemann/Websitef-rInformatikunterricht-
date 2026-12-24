// What the user has chosen, and a minimal way to tell the other modules about changes.
import { meta, type AreaProps, type Level, type View } from './national-data';

export interface Selection {
  p: AreaProps;
  level: Level;
}

export const state = {
  radiusIdx: 2, // 300 m, the radius of the suggestions
  view: 'all' as View,
  selected: null as Selection | null,
  near: false, // list "Defis in deiner Nähe" is open
  squares: false, // 1 km squares instead of areas (only below the zoom of the 100 m cells)
  showAeds: true,
  showRecs: true,
};

/** filter: distance or view · selection: area or near list · layers: zoom, visible layers */
type Topic = 'filter' | 'selection' | 'layers';
const listeners: Record<Topic, (() => void)[]> = { filter: [], selection: [], layers: [] };
export const on = (topic: Topic, fn: () => void): void => void listeners[topic].push(fn);
export const emit = (topic: Topic): void => listeners[topic].forEach((fn) => fn());

export const radius = (): number => meta.radii_m[state.radiusIdx];
export const rateOf = (p: AreaProps, view: View = state.view): number | null => p.cov[view][state.radiusIdx] ?? null;
