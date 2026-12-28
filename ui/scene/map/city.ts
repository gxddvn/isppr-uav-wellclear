// Читає файл міста (його будова — в omyn/data/cities/city_map.py) і готує все, що малює сцена. Працює у фоні.

import { areaOf, decoded, filled, insideOf, type Line, type Mesh, partsOf, ribbons } from "./shapes";

export const AREAS = ["forests", "parks", "water", "buildings"] as const;
export type Area = (typeof AREAS)[number];
export const LINES = ["rivers", "paths", "service", "streets", "middle", "major", "rail"] as const;
export type LineKind = (typeof LINES)[number];
export type NameKind = "district" | "water" | "park" | "major" | "middle" | "street";

export interface Name {
  readonly kind: NameKind;
  readonly district?: string; // чия це назва, якщо це район
  readonly text: string;
  readonly english?: string;
  readonly x: number;
  readonly y: number;
  readonly size: number; // наскільки велике назване, метри
  readonly along?: readonly [number, number]; // напрям вулиці
}

export interface District {
  readonly id: string;
  readonly name: string;
  readonly english?: string;
  readonly walls: readonly Line[];
  readonly top: Mesh;
  readonly x: number; // де підпис
  readonly y: number;
}

export interface CityMap {
  readonly areas: Readonly<Record<Area, Mesh[]>>;
  readonly lines: Readonly<Record<LineKind, Mesh[]>>;
  readonly borders: Mesh[];
  readonly districts: readonly District[];
  readonly names: readonly Name[];
}

export interface Item {
  readonly kind?: string;
  readonly name?: string;
  readonly lines?: readonly (readonly number[])[];
  readonly contours?: readonly (readonly number[])[];
}

export interface About {
  readonly step: number;
  readonly border: readonly (readonly number[])[];
  readonly districts: readonly {
    readonly id: string;
    readonly name: string;
    readonly name_en?: string;
    readonly contours: readonly (readonly number[])[];
  }[];
}

const TILE = 2000; // сторона квадрата, на які поділено дрібне: його багато, а видно лише поблизу, метри
const ROADS: Record<string, LineKind> = {
  motorway: "major",
  trunk: "major",
  primary: "major",
  secondary: "middle",
  tertiary: "middle",
  residential: "streets",
  unclassified: "streets",
  living_street: "streets",
  pedestrian: "streets",
  road: "streets",
  service: "service",
  track: "service",
  rail: "rail",
  river: "rivers",
  canal: "rivers",
  stream: "rivers",
};
const NAMED: Partial<Record<LineKind, NameKind>> = { major: "major", middle: "middle", streets: "street" };
const REPEAT = 900; // назву довгої вулиці повторюємо через стільки метрів

/** Рядки файлу: перший про саме місто, далі по одному на шар. */
export function read(rows: Iterable<string>): CityMap {
  let step = 0.1;
  let about: About | undefined;
  const areas = Object.fromEntries(AREAS.map((area) => [area, [] as Mesh[]])) as Record<Area, Mesh[]>;
  const lines = Object.fromEntries(LINES.map((kind) => [kind, [] as Line[]])) as Record<LineKind, Line[]>;
  const names: Name[] = [];
  for (const row of rows) {
    if (!row) continue;
    if (!about) {
      about = JSON.parse(row) as About;
      step = about.step;
      continue;
    }
    const { layer, items } = JSON.parse(row) as { layer: string; items: Item[] };
    if ((AREAS as readonly string[]).includes(layer)) {
      const shapes = items.map(({ contours = [] }) => contours.map((one) => decoded(one, step)));
      areas[layer as Area] = filled(shapes, layer === "buildings" ? TILE : 0);
      // Лісові квартали підписані самими числами, на карті вони нічого не кажуть
      if (layer !== "buildings")
        for (const [index, { name }] of items.entries())
          if (name && /\p{L}/u.test(name))
            names.push(...areaName(name, shapes[index] ?? [], layer === "water" ? "water" : "park"));
      continue;
    }
    for (const item of items) {
      const kind = ROADS[item.kind ?? ""] ?? "paths";
      const own = (item.lines ?? []).map((one) => decoded(one, step));
      for (const line of own) lines[kind].push(line);
      const named = NAMED[kind];
      if (item.name && named) names.push(...streetNames(item.name, own, named));
    }
  }
  const districts = (about?.districts ?? []).map((one) => district(one, step));
  return {
    areas,
    lines: {
      rivers: ribbons(lines.rivers, { round: true }),
      paths: ribbons(lines.paths, { tile: TILE }),
      service: ribbons(lines.service, { tile: TILE, round: true }),
      streets: ribbons(lines.streets, { tile: TILE * 2, round: true }),
      middle: ribbons(lines.middle, { round: true }),
      major: ribbons(lines.major, { round: true }),
      rail: ribbons(lines.rail),
    },
    borders: ribbons(closed(districts.length ? districts.flatMap(({ walls }) => walls) : borderOf(about, step))),
    districts,
    names: [...districts.map(districtName), ...names],
  };
}

function borderOf(about: About | undefined, step: number): Line[] {
  return (about?.border ?? []).map((one) => decoded(one, step));
}

/** Контур як лінія, що повертається у свій початок. */
function closed(rings: readonly Line[]): Line[] {
  return rings.map((ring) => new Float64Array([...ring, ...ring.slice(0, 2)]));
}

function district({ id, name, name_en, contours }: About["districts"][number], step: number): District {
  const walls = contours.map((one) => decoded(one, step));
  const [largest = [new Float64Array(2)] as [Line]] = partsOf(walls);
  const [x, y] = insideOf(largest);
  const [top] = filled([walls]) as [Mesh];
  return { id, name, ...(name_en ? { english: name_en } : {}), walls, top, x, y };
}

function districtName({ id, name, english, x, y, top: { box } }: District): Name {
  const size = Math.min(box[2] - box[0], box[3] - box[1]);
  return { kind: "district", district: id, text: name, ...(english ? { english } : {}), x, y, size };
}

function areaName(text: string, rings: readonly Line[], kind: NameKind): Name[] {
  const [largest] = partsOf(rings);
  if (!largest) return [];
  const [x, y] = insideOf(largest);
  return [{ kind, text, x, y, size: Math.sqrt(areaOf(largest[0])) }];
}

/** Назва посередині кожного досить далекого шматка вулиці. */
function streetNames(text: string, lines: readonly Line[], kind: NameKind): Name[] {
  const found: Name[] = [];
  const long = lines.map((line) => ({ line, size: lengthOf(line) })).sort((one, other) => other.size - one.size);
  for (const { line, size } of long) {
    const middle = Math.max(2 * Math.floor(line.length / 4), 2);
    const [x1, y1, x2, y2] = [...line.slice(middle - 2, middle + 2)] as [number, number, number, number];
    const [x, y] = [(x1 + x2) / 2, (y1 + y2) / 2];
    if (found.some((other) => Math.hypot(other.x - x, other.y - y) < REPEAT)) continue;
    const step = Math.hypot(x2 - x1, y2 - y1) || 1;
    found.push({ kind, text, x, y, size, along: [(x2 - x1) / step, (y2 - y1) / step] });
  }
  return found;
}

function lengthOf(line: Line): number {
  let length = 0;
  for (let index = 2; index < line.length; index += 2)
    length += Math.hypot(
      (line[index] as number) - (line[index - 2] as number),
      (line[index + 1] as number) - (line[index - 1] as number),
    );
  return length;
}
