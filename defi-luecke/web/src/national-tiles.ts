// Canvas tile layer for many small symbols (cells, 1 km squares, AEDs) without one Leaflet object
// each. Tiles are drawn in short time slices, so dragging and zooming stay smooth on phones.
import L from 'leaflet';

import type { Tile } from './cells';

const SLICE_MS = 8;
/** At most one job per tile: it paints whatever is current when its turn comes. */
const jobs = new Map<HTMLCanvasElement, () => void>();

function work(): void {
  const end = performance.now() + SLICE_MS;
  for (const [tile, job] of jobs) {
    jobs.delete(tile);
    job();
    if (performance.now() >= end) break;
  }
  if (jobs.size) requestAnimationFrame(work);
}

export class CanvasTiles extends L.GridLayer {
  private readonly paint: (ctx: CanvasRenderingContext2D, t: Tile) => void;

  constructor(paint: (ctx: CanvasRenderingContext2D, t: Tile) => void, options: L.GridLayerOptions) {
    super({ updateWhenIdle: false, updateInterval: 100, keepBuffer: 1, ...options });
    this.paint = paint;
  }

  protected createTile(coords: L.Coords, done: L.DoneCallback): HTMLElement {
    const tile = L.DomUtil.create('canvas') as HTMLCanvasElement;
    this.draw(tile, coords, () => done(undefined, tile));
    return tile;
  }

  /** Draw all tiles again in place (new data, other distance or view) without flicker. */
  repaint(): void {
    for (const t of Object.values(this._tiles ?? {})) {
      if (t.current) this.draw(t.el as HTMLCanvasElement, t.coords);
    }
  }

  private draw(tile: HTMLCanvasElement, coords: L.Coords, done?: () => void): void {
    if (jobs.has(tile)) return;
    if (!jobs.size) requestAnimationFrame(work);
    jobs.set(tile, () => {
      if (!tile.isConnected) return; // dropped in the meantime
      const size = this.getTileSize().x;
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      tile.width = tile.height = Math.round(size * ratio); // also clears the canvas
      const ctx = tile.getContext('2d')!;
      ctx.scale(ratio, ratio);
      this.paint(ctx, { z: coords.z, x0: coords.x * size, y0: coords.y * size, size });
      done?.();
    });
  }
}
