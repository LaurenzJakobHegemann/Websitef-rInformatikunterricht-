// Populated 100 m cells of the 2022 census: decoding (format: pipeline/national_cells.py),
// position on the web map, drawing and hit test. No Leaflet and no DOM here.
import { FAR, FAR_BREAKS_M, NEAR, NEAR_BREAKS_M, ORANGE, WHITE } from './brand';

export interface CellFile {
  ags: string;
  n: number;
  step_m: number;
  blocks: number[]; // [bx, by, count, …]: 1 km block index in EPSG:3035
  cell: string;
  pop: string;
  pop_big: Record<string, number>;
  d: { all: string; night_strict: string };
}
export type CellScenario = keyof CellFile['d'];

// ---------------------------------------------------------------- projection

// ETRS89 / LAEA Europe (EPSG:3035): GRS80, centre 52° N 10° E, false origin 4 321 000 / 3 210 000 m.
const A = 6378137;
const E2 = (2 - 1 / 298.257222101) / 298.257222101;
const E = Math.sqrt(E2);
const RAD = Math.PI / 180;
const LAT0 = 52 * RAD;
const LON0 = 10 * RAD;
const authalic = (sin: number) =>
  (1 - E2) * (sin / (1 - E2 * sin * sin) - Math.log((1 - E * sin) / (1 + E * sin)) / (2 * E));
const QP = authalic(1);
const RQ = A * Math.sqrt(QP / 2);
const BETA0 = Math.asin(authalic(Math.sin(LAT0)) / QP);
const D = (A * Math.cos(LAT0)) / Math.sqrt(1 - E2 * Math.sin(LAT0) ** 2) / (RQ * Math.cos(BETA0));

/** EPSG:3035 metres -> [longitude, latitude] in degrees (checked against pyproj, < 1 mm). */
export function laeaToLonLat(x: number, y: number): [number, number] {
  const u = (x - 4321000) / D;
  const v = (y - 3210000) * D;
  const rho = Math.hypot(u, v);
  if (rho === 0) return [10, 52];
  const c = 2 * Math.asin(rho / (2 * RQ));
  const [sinC, cosC] = [Math.sin(c), Math.cos(c)];
  const beta = Math.asin(cosC * Math.sin(BETA0) + (v * sinC * Math.cos(BETA0)) / rho);
  const lon = LON0 + Math.atan2(u * sinC, rho * Math.cos(BETA0) * cosC - v * Math.sin(BETA0) * sinC);
  const lat =
    beta +
    (E2 / 3 + (31 * E2 ** 2) / 180 + (517 * E2 ** 3) / 5040) * Math.sin(2 * beta) +
    ((23 * E2 ** 2) / 360 + (251 * E2 ** 3) / 3780) * Math.sin(4 * beta) +
    ((761 * E2 ** 3) / 45360) * Math.sin(6 * beta);
  return [lon / RAD, lat / RAD];
}

/** Degrees -> web mercator "world" units: 0..1 from west to east and from north to south. */
export function toWorld(lon: number, lat: number): [number, number] {
  return [lon / 360 + 0.5, 0.5 - Math.log(Math.tan(Math.PI / 4 + (lat * RAD) / 2)) / (2 * Math.PI)];
}

// ---------------------------------------------------------------- decoding

const bytes = (b64: string) => Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));

/** All cells of one district, ready to draw. */
export class CellSet {
  readonly ags: string;
  readonly step: number;
  readonly pos: Uint8Array; // row * 10 + column inside the block (row from south)
  readonly pop: Uint16Array;
  readonly code: Record<CellScenario, Uint8Array>; // distance ≤ code * step, 255 = farther
  readonly first: Uint32Array; // first cell of each block, plus the total
  /** Per 1 km block: south-west corner, 100 m to the east, 100 m to the north (world units). */
  readonly geo: Float64Array;
  /** West, north, east, south edge of all blocks (world units). */
  readonly box: [number, number, number, number] = [1, 1, 0, 0];

  constructor(f: CellFile) {
    this.ags = f.ags;
    this.step = f.step_m;
    this.pos = bytes(f.cell);
    this.pop = Uint16Array.from(bytes(f.pop));
    for (const [i, v] of Object.entries(f.pop_big)) this.pop[+i] = v;
    this.code = { all: bytes(f.d.all), night_strict: bytes(f.d.night_strict) };
    const count = f.blocks.length / 3;
    this.first = new Uint32Array(count + 1);
    this.geo = new Float64Array(count * 6);
    for (let b = 0; b < count; b++) {
      const x = f.blocks[b * 3] * 1000;
      const y = f.blocks[b * 3 + 1] * 1000;
      const sw = toWorld(...laeaToLonLat(x, y));
      const se = toWorld(...laeaToLonLat(x + 1000, y));
      const nw = toWorld(...laeaToLonLat(x, y + 1000));
      this.geo.set(
        [sw[0], sw[1], (se[0] - sw[0]) / 10, (se[1] - sw[1]) / 10, (nw[0] - sw[0]) / 10, (nw[1] - sw[1]) / 10],
        b * 6,
      );
      this.first[b + 1] = this.first[b] + f.blocks[b * 3 + 2];
      const km = se[0] - sw[0];
      const [w, n, e, s] = this.box; // with 10 % margin because the blocks are slightly tilted
      this.box = [Math.min(w, sw[0] - 0.1 * km), Math.min(n, sw[1] - 1.1 * km), Math.max(e, sw[0] + 1.1 * km), Math.max(s, sw[1] + 0.1 * km)];
    }
  }

  overlaps(x0: number, y0: number, x1: number, y1: number): boolean {
    const [w, n, e, s] = this.box;
    return x0 <= e && x1 >= w && y0 <= s && y1 >= n;
  }
}

export interface CellHit {
  pop: number;
  /** Upper bound of the walking distance in m; null = farther than the data tell. */
  dist: number | null;
  ring: [number, number][]; // corners in world units
}

/** Populated cell at a point (world units), or null. */
export function cellAt(sets: Iterable<CellSet>, x: number, y: number, scenario: CellScenario): CellHit | null {
  for (const s of sets) {
    if (!s.overlaps(x, y, x, y)) continue;
    for (let b = 0, g = 0; g < s.geo.length; b++, g += 6) {
      const dx = x - s.geo[g];
      const dy = y - s.geo[g + 1];
      const span = 11 * s.geo[g + 2];
      if (Math.abs(dx) > span || Math.abs(dy) > span) continue;
      const [ex, ey, nx, ny] = s.geo.subarray(g + 2, g + 6);
      const det = ex * ny - ey * nx;
      const col = Math.floor((dx * ny - dy * nx) / det);
      const row = Math.floor((ex * dy - ey * dx) / det);
      if (col < 0 || col > 9 || row < 0 || row > 9) continue;
      const end = s.first[b + 1];
      const i = s.pos.subarray(s.first[b], end).indexOf(row * 10 + col) + s.first[b];
      if (i < s.first[b]) continue;
      const at = (c: number, r: number): [number, number] => [
        s.geo[g] + c * ex + r * nx,
        s.geo[g + 1] + c * ey + r * ny,
      ];
      const code = s.code[scenario][i];
      return {
        pop: s.pop[i],
        dist: code === 255 ? null : code * s.step,
        ring: [at(col, row), at(col + 1, row), at(col + 1, row + 1), at(col, row + 1)],
      };
    }
  }
  return null;
}

// ---------------------------------------------------------------- drawing

/** Part of the world to draw: origin and size in pixels at zoom z. */
export interface Tile {
  z: number;
  x0: number;
  y0: number;
  size: number;
}

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

/**
 * Small squares are written straight into the pixels of the tile. As paths, the thousands of cells
 * of a city would take about 50 times longer, and at this size nobody sees that they are upright.
 * Squares below one pixel (`tiny`) are painted larger and then shrunk, which averages their colours.
 */
class Pixels {
  /** Painted pixels per CSS pixel. */
  readonly ratio: number;
  private readonly n: number;
  private readonly image: ImageData;
  private readonly data: Uint32Array;

  constructor(private readonly ctx: CanvasRenderingContext2D, private readonly size: number, tiny = false) {
    this.n = tiny ? 4 * size : ctx.canvas.width;
    this.ratio = this.n / size;
    this.image = ctx.createImageData(this.n, this.n);
    this.data = new Uint32Array(this.image.data.buffer);
  }
  /** '#rrggbb' as one number in the byte order of the canvas. */
  static color(hex: string): number {
    const v = parseInt(hex.slice(1), 16);
    return (0xff000000 | ((v & 0xff) << 16) | (v & 0xff00) | (v >> 16)) >>> 0;
  }
  rect(x0: number, y0: number, x1: number, y1: number, color: number): void {
    const [left, right] = [Math.max(0, x0), Math.min(this.n, x1)];
    if (left >= right) return;
    for (let y = Math.max(0, y0); y < Math.min(this.n, y1); y++) this.data.fill(color, y * this.n + left, y * this.n + right);
  }
  show(): void {
    if (this.n === this.ctx.canvas.width) return this.ctx.putImageData(this.image, 0, 0);
    const large = document.createElement('canvas');
    large.width = large.height = this.n;
    large.getContext('2d')!.putImageData(this.image, 0, 0);
    this.ctx.imageSmoothingQuality = 'high';
    this.ctx.drawImage(large, 0, 0, this.size, this.size);
  }
}

/** Adds a square with half diagonals a and b around (x, y); reversed squares cut a hole. */
function square(path: Path2D, x: number, y: number, ax: number, ay: number, bx: number, by: number, hole = false): void {
  path.moveTo(x - ax, y - ay);
  if (hole) {
    path.lineTo(x - bx, y - by);
    path.lineTo(x + ax, y + ay);
    path.lineTo(x + bx, y + by);
  } else {
    path.lineTo(x + bx, y + by);
    path.lineTo(x + ax, y + ay);
    path.lineTo(x - bx, y - by);
  }
  path.closePath();
}

/** Centre of a cell in the tile, its class (index into NEAR, -1 = gap), and 100 m to the east and north. */
type UseCell = (x: number, y: number, k: number, ex: number, ey: number, nx: number, ny: number) => void;

function eachCell(t: Tile, sets: Iterable<CellSet>, scenario: CellScenario, radius: number, use: UseCell): void {
  const world = 256 * 2 ** t.z;
  for (const s of sets) {
    if (!s.overlaps(t.x0 / world, t.y0 / world, (t.x0 + t.size) / world, (t.y0 + t.size) / world)) continue;
    const { geo, first, pos } = s;
    const code = s.code[scenario];
    const limits = NEAR_BREAKS_M.map((m) => (m <= radius ? m / s.step : -1));
    for (let b = 0, g = 0; g < geo.length; b++, g += 6) {
      const x = geo[g] * world - t.x0;
      const y = geo[g + 1] * world - t.y0;
      const ex = geo[g + 2] * world;
      if (x > t.size + ex || x + 11 * ex < 0 || y < -ex || y - 11 * ex > t.size) continue;
      const ey = geo[g + 3] * world;
      const nx = geo[g + 4] * world;
      const ny = geo[g + 5] * world;
      for (let i = first[b]; i < first[b + 1]; i++) {
        const c = (pos[i] % 10) + 0.5;
        const r = Math.floor(pos[i] / 10) + 0.5;
        const cx = x + c * ex + r * nx;
        const cy = y + c * ey + r * ny;
        if (cx < -ex || cy < -ex || cx > t.size + ex || cy > t.size + ex) continue;
        use(cx, cy, limits.findIndex((lim) => code[i] <= lim), ex, ey, nx, ny);
      }
    }
  }
}

/** Up to this zoom cells are about 9 px wide or less. */
const SMALL_CELL_ZOOM = 13;

/**
 * Blue squares (darker = closer) up to the radius, white squares with an orange frame beyond it.
 * `see` (0..1): how much of the background map shines through; the frames stay solid.
 */
export function paintCells(
  ctx: CanvasRenderingContext2D,
  t: Tile,
  sets: Iterable<CellSet>,
  scenario: CellScenario,
  radius: number,
  see: number,
): void {
  if (t.z <= SMALL_CELL_ZOOM) {
    const p = new Pixels(ctx, t.size);
    const [white, orange, ...near] = [WHITE, ORANGE, ...NEAR].map(Pixels.color);
    eachCell(t, sets, scenario, radius, (x, y, k, ex) => {
      const size = ex * p.ratio;
      const [x0, x1] = [Math.round((x - ex / 2) * p.ratio), Math.round((x + ex / 2) * p.ratio)];
      const [y0, y1] = [Math.round((y - ex / 2) * p.ratio), Math.round((y + ex / 2) * p.ratio)];
      const joint = Math.max(1, Math.round(size * 0.1));
      p.rect(x0, y0, x1, y1, white);
      p.rect(x0, y0, x1 - joint, y1 - joint, k < 0 ? orange : near[k]);
      if (k < 0) p.rect(x0 + joint, y0 + joint, x1 - 2 * joint, y1 - 2 * joint, white);
    });
    p.show();
    return;
  }
  const joint = new Path2D();
  const gapFrame = new Path2D();
  const near = NEAR.map(() => new Path2D());
  const nearFrame = NEAR.map(() => new Path2D());
  eachCell(t, sets, scenario, radius, (x, y, k, ex, ey, nx, ny) => {
    // half diagonals of the full square; the drawn square leaves a small white joint
    const [ax, ay, bx, by] = [(ex + nx) / 2, (ey + ny) / 2, (ex - nx) / 2, (ey - ny) / 2];
    const outer = 1 - clamp(ex * 0.1, 0.8, 2) / ex;
    const inner = outer - (2 * clamp(ex * 0.11, 0.9, 3)) / ex;
    square(joint, x, y, ax, ay, bx, by);
    if (k >= 0) square(near[k], x, y, ax * outer, ay * outer, bx * outer, by * outer);
    if (k >= 0 && !see) return;
    const frame = k < 0 ? gapFrame : nearFrame[k];
    square(frame, x, y, ax * outer, ay * outer, bx * outer, by * outer);
    square(frame, x, y, ax * inner, ay * inner, bx * inner, by * inner, true);
  });
  const fill = (path: Path2D, color: string, alpha: number) => {
    ctx.globalAlpha = alpha;
    ctx.fillStyle = color;
    ctx.fill(path);
  };
  fill(joint, WHITE, 1 - see);
  near.forEach((path, k) => fill(path, NEAR[k], 1 - see * 0.8));
  nearFrame.forEach((path, k) => fill(path, NEAR[k], 1));
  fill(gapFrame, ORANGE, 1);
}

// ---------------------------------------------------------------- 1 km squares

/** 1 km squares of one state (data/de/grid): centre, half diagonals and distance class. */
export class GridSet {
  readonly x: Float64Array;
  readonly y: Float64Array;
  readonly lon: Float32Array;
  readonly half: Float64Array; // half edge length in world units
  readonly d: Record<CellScenario, number[]>;

  constructor(f: { scale: number; lon: number[]; lat: number[] } & Record<CellScenario, number[]>) {
    const n = f.lon.length;
    this.x = new Float64Array(n);
    this.y = new Float64Array(n);
    this.lon = new Float32Array(n);
    this.half = new Float64Array(n);
    this.d = { all: f.all, night_strict: f.night_strict };
    for (let i = 0; i < n; i++) {
      const [lon, lat] = [f.lon[i] * f.scale, f.lat[i] * f.scale];
      [this.x[i], this.y[i]] = toWorld(lon, lat);
      this.lon[i] = lon;
      this.half[i] = 500 / (2 * Math.PI * A * Math.cos(lat * RAD));
    }
  }
}

export const GRID_BREAKS_M = [...NEAR_BREAKS_M, ...FAR_BREAKS_M];
export const GRID_COLORS = [...NEAR, ...FAR];

const SMALL_SQUARE_ZOOM = 10; // up to about 11 px wide
const TINY_SQUARE_ZOOM = 7; // about 1 px or less

export function paintGrid(ctx: CanvasRenderingContext2D, t: Tile, sets: Iterable<GridSet>, scenario: CellScenario): void {
  const world = 256 * 2 ** t.z;
  const small = t.z <= SMALL_SQUARE_ZOOM ? new Pixels(ctx, t.size, t.z <= TINY_SQUARE_ZOOM) : null;
  const colors = GRID_COLORS.map(Pixels.color);
  const paths = GRID_COLORS.map(() => new Path2D());
  for (const s of sets) {
    const d = s.d[scenario];
    for (let i = 0; i < d.length; i++) {
      const h = s.half[i] * world;
      const x = s.x[i] * world - t.x0;
      const y = s.y[i] * world - t.y0;
      if (x < -h * 2 || y < -h * 2 || x > t.size + h * 2 || y > t.size + h * 2) continue;
      const hit = d[i] < 0 ? -1 : GRID_BREAKS_M.findIndex((lim) => d[i] <= lim);
      const k = hit < 0 ? GRID_COLORS.length - 1 : hit;
      if (small) {
        const joint = h * small.ratio > 2 ? 1 : 0;
        const edge = (v: number) => Math.round(v * small.ratio);
        const [x0, y0] = [edge(x - h), edge(y - h)];
        small.rect(x0, y0, Math.max(x0 + 1, edge(x + h) - joint), Math.max(y0 + 1, edge(y + h) - joint), colors[k]);
      } else {
        // the grid is tilted against true north by about (lon - 10°) * sin(lat)
        const w = h - 1;
        const tilt = (s.lon[i] - 10) * RAD * 0.78;
        const [c, q] = [Math.cos(tilt) * w, Math.sin(tilt) * w];
        square(paths[k], x, y, c + q, q - c, c - q, c + q);
      }
    }
  }
  if (small) return small.show();
  paths.forEach((path, k) => {
    ctx.fillStyle = GRID_COLORS[k];
    ctx.fill(path);
  });
}
