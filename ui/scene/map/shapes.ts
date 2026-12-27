// З ліній і контурів файлу міста робить те, що розуміє відеокарта: трикутники. Без three.js, щоб працювати у фоні.

import { Earcut } from "three/src/extras/Earcut.js";

/** x та y підряд, метри. */
export type Line = Float64Array;

export interface Mesh {
  readonly positions: Float32Array; // x, y
  readonly sides?: Float32Array; // лише в доріг: куди й на скільки півширин відступити від осі
  readonly indices: Uint32Array;
  readonly box: readonly [west: number, south: number, east: number, north: number];
}

/** У файлі — перша точка й зсуви наступних, у кроках по step метрів. */
export function decoded(steps: readonly number[], step: number): Line {
  const line = new Float64Array(steps.length);
  let [x, y] = [0, 0];
  for (let index = 0; index + 1 < steps.length; index += 2) {
    x += steps[index] as number;
    y += steps[index + 1] as number;
    line[index] = x * step;
    line[index + 1] = y * step;
  }
  return line;
}

export function areaOf(ring: Line): number {
  let twice = 0;
  for (let index = 0; index < ring.length; index += 2) {
    const next = (index + 2) % ring.length;
    twice +=
      (ring[index] as number) * (ring[next + 1] as number) - (ring[next] as number) * (ring[index + 1] as number);
  }
  return Math.abs(twice) / 2;
}

export function isInside(x: number, y: number, ring: Line): boolean {
  let inside = false;
  for (let index = 0, before = ring.length - 2; index < ring.length; before = index, index += 2) {
    const [x1, y1, x2, y2] = [ring[index], ring[index + 1], ring[before], ring[before + 1]] as [
      number,
      number,
      number,
      number,
    ];
    if (y1 > y !== y2 > y && x < x1 + ((x2 - x1) * (y - y1)) / (y2 - y1)) inside = !inside;
  }
  return inside;
}

/**
 * Контури об'єкта, розкладені на частини: зовнішній контур і його дірки. У файлі вони перемішані, а правило одне: точка
 * всередині, коли навколо неї непарна кількість контурів. Тому острів у дірці — це знову окрема частина.
 */
export function partsOf(rings: readonly Line[]): [Line, ...Line[]][] {
  const sorted = rings.filter(({ length }) => length >= 6).toSorted((one, other) => areaOf(other) - areaOf(one));
  if (sorted.length < 2) return sorted.map((ring) => [ring]);
  const parts = new Map<Line, [Line, ...Line[]]>();
  for (const [index, ring] of sorted.entries()) {
    const around = sorted.slice(0, index).filter((other) => isInside(...insideOf([ring]), other));
    const owner = around.at(-1);
    if (around.length % 2 && owner) parts.get(owner)?.push(ring);
    else parts.set(ring, [ring]);
  }
  return [...parts.values()];
}

/** Точка всередині області, а не в її дірці: середина найширшого проміжку посеред її висоти. */
export function insideOf([outer, ...holes]: readonly [Line, ...Line[]]): [number, number] {
  let [low, high] = [Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY];
  for (let index = 1; index < outer.length; index += 2) {
    low = Math.min(low, outer[index] as number);
    high = Math.max(high, outer[index] as number);
  }
  const y = (low + high) / 2 + 0.037; // трохи вбік, щоб не влучити у вершину
  const crossings: number[] = [];
  for (const ring of [outer, ...holes])
    for (let index = 0; index < ring.length; index += 2) {
      const next = (index + 2) % ring.length;
      const [x1, y1, x2, y2] = [ring[index], ring[index + 1], ring[next], ring[next + 1]] as [
        number,
        number,
        number,
        number,
      ];
      if (y1 > y !== y2 > y) crossings.push(x1 + ((x2 - x1) * (y - y1)) / (y2 - y1));
    }
  crossings.sort((one, other) => one - other);
  let [from, to] = [outer[0] as number, outer[0] as number];
  for (let index = 0; index + 1 < crossings.length; index += 2) {
    const [west, east] = [crossings[index], crossings[index + 1]] as [number, number];
    if (east - west > to - from) [from, to] = [west, east];
  }
  return [(from + to) / 2, crossings.length ? y : (outer[1] as number)];
}

/** Складає трикутники, доки не попросять готове. */
class Builder {
  readonly #positions: number[] = [];
  readonly #sides: number[] = [];
  readonly #indices: number[] = [];

  get count(): number {
    return this.#positions.length / 2;
  }

  point(x: number, y: number, side?: readonly [number, number]): number {
    this.#positions.push(x, y);
    if (side) this.#sides.push(...side);
    return this.count - 1;
  }

  triangle(a: number, b: number, c: number): void {
    this.#indices.push(a, b, c);
  }

  mesh(): Mesh {
    const box: [number, number, number, number] = [Infinity, Infinity, -Infinity, -Infinity];
    for (let index = 0; index < this.#positions.length; index += 2) {
      const [x, y] = [this.#positions[index], this.#positions[index + 1]] as [number, number];
      box[0] = Math.min(box[0], x);
      box[1] = Math.min(box[1], y);
      box[2] = Math.max(box[2], x);
      box[3] = Math.max(box[3], y);
    }
    return {
      positions: new Float32Array(this.#positions),
      ...(this.#sides.length ? { sides: new Float32Array(this.#sides) } : {}),
      indices: new Uint32Array(this.#indices),
      box,
    };
  }
}

/** Ділить роботу на квадрати, щоб малювати лише ті, які видно. size 0 — усе одним шматком. */
class Tiles {
  readonly #size: number;
  readonly #tiles = new Map<string, Builder>();

  constructor(size: number) {
    this.#size = size;
  }

  at(x: number, y: number): Builder {
    const key = this.#size ? `${Math.floor(x / this.#size)} ${Math.floor(y / this.#size)}` : "";
    const tile = this.#tiles.get(key) ?? new Builder();
    this.#tiles.set(key, tile);
    return tile;
  }

  meshes(): Mesh[] {
    return [...this.#tiles.values()].filter(({ count }) => count).map((one) => one.mesh());
  }
}

/** Залиті області з правильними дірками. */
export function filled(items: Iterable<readonly Line[]>, tile = 0): Mesh[] {
  const tiles = new Tiles(tile);
  for (const rings of items)
    for (const part of partsOf(rings)) {
      const [outer] = part;
      const builder = tiles.at(outer[0] as number, outer[1] as number);
      const first = builder.count;
      const flat: number[] = [];
      const holes: number[] = [];
      for (const ring of part) {
        if (flat.length) holes.push(flat.length / 2);
        for (const value of ring) flat.push(value);
      }
      for (let index = 0; index < flat.length; index += 2)
        builder.point(flat[index] as number, flat[index + 1] as number);
      const found = Earcut.triangulate(flat, holes);
      for (let index = 0; index < found.length; index += 3)
        builder.triangle(
          first + (found[index] as number),
          first + (found[index + 1] as number),
          first + (found[index + 2] as number),
        );
    }
  return tiles.meshes();
}

const SHARP = 0.5; // косинус половини повороту: різкіший кут заокруглюємо, інакше він вистромиться голкою
const ROUND = 3; // стільки проміжних точок у заокругленого кінця

/**
 * Стрічки замість ліній. Ширину додає відеокарта: сторона каже лише куди відступити від осі. Тому дорога може бути не
 * вужчою за стільки точок екрана, на скільки здалеку її ще видно.
 */
export function ribbons(lines: Iterable<Line>, { tile = 0, round = false } = {}): Mesh[] {
  const tiles = new Tiles(tile);
  for (const line of lines) {
    const count = line.length / 2;
    if (count < 2) continue;
    const builder = tiles.at(line[0] as number, line[1] as number);
    const at = (index: number) => [line[index * 2], line[index * 2 + 1]] as [number, number];
    let before: [number, number] | null = null; // сторона попереднього відрізка
    let edge: [number, number] | null = null; // дві останні вершини
    for (let index = 0; index + 1 < count; index += 1) {
      const [x, y] = at(index);
      const [nextX, nextY] = at(index + 1);
      const length = Math.hypot(nextX - x, nextY - y);
      if (!length) continue;
      const side: [number, number] = [-(nextY - y) / length, (nextX - x) / length];
      if (before && edge) {
        const [sumX, sumY] = [before[0] + side[0], before[1] + side[1]];
        const half = Math.hypot(sumX, sumY) / 2; // косинус половини повороту
        if (half > SHARP) {
          const miter: [number, number] = [sumX / 2 / half ** 2, sumY / 2 / half ** 2];
          edge = strip(builder, edge, x, y, miter);
        } else {
          strip(builder, edge, x, y, before);
          fan(builder, x, y, before, 2 * Math.PI, 8);
          edge = start(builder, x, y, side);
        }
      } else {
        if (round) fan(builder, x, y, side, Math.PI, ROUND);
        edge = start(builder, x, y, side);
      }
      before = side;
    }
    if (!before || !edge) continue;
    const [x, y] = at(count - 1);
    strip(builder, edge, x, y, before);
    if (round) fan(builder, x, y, [-before[0], -before[1]], Math.PI, ROUND);
  }
  return tiles.meshes();
}

function start(builder: Builder, x: number, y: number, side: readonly [number, number]): [number, number] {
  return [builder.point(x, y, side), builder.point(x, y, [-side[0], -side[1]])];
}

function strip(
  builder: Builder,
  [left, right]: readonly [number, number],
  x: number,
  y: number,
  side: readonly [number, number],
): [number, number] {
  const [nextLeft, nextRight] = start(builder, x, y, side);
  builder.triangle(left, right, nextLeft);
  builder.triangle(nextLeft, right, nextRight);
  return [nextLeft, nextRight];
}

/** Кругла частина навколо точки, від сторони side проти годинникової стрілки. */
function fan(
  builder: Builder,
  x: number,
  y: number,
  side: readonly [number, number],
  angle: number,
  steps: number,
): void {
  const center = builder.point(x, y, [0, 0]);
  let last = builder.point(x, y, side);
  for (let step = 1; step <= steps + 1; step += 1) {
    const [cos, sin] = [Math.cos((angle * step) / (steps + 1)), Math.sin((angle * step) / (steps + 1))];
    const next = builder.point(x, y, [side[0] * cos - side[1] * sin, side[0] * sin + side[1] * cos]);
    builder.triangle(center, last, next);
    last = next;
  }
}
