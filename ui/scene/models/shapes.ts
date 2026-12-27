// З чого складено моделі: гладкі корпуси, крила, балки й ґрати. Метри, ніс на північ, тобто вздовж −z.

import {
  BufferGeometry,
  CylinderGeometry,
  Float32BufferAttribute,
  Group,
  Mesh,
  MeshStandardMaterial,
  Quaternion,
  Vector3,
} from "three";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";

export type Place = readonly [x: number, y: number, z: number];

/** Переріз корпусу: овал завширшки w і заввишки h, з центром на висоті y. */
export interface Section {
  readonly z: number;
  readonly y?: number;
  readonly w: number;
  readonly h: number;
}

/** Переріз крила: x — уздовж розмаху, z — передній край, chord — ширина. */
export interface Rib {
  readonly x: number;
  readonly y?: number;
  readonly z: number;
  readonly chord: number;
  readonly thick: number;
}

const AROUND = 24; // точок навколо корпусу
const SQUARE = 0.75; // 1 — овал, менше — кутастіший
// Половина профілю крила: частка хорди й частка товщини
const PROFILE = [
  [0, 0],
  [0.03, 0.55],
  [0.12, 0.9],
  [0.3, 1],
  [0.6, 0.65],
  [1, 0.06],
] as const;

/** Поверхня, натягнута на кільця точок, із закритими кінцями. */
function skin(rings: readonly (readonly Place[])[]): BufferGeometry {
  const around = rings[0]?.length ?? 0;
  const index: number[] = [];
  for (let ring = 0; ring + 1 < rings.length; ring += 1)
    for (let one = 0; one < around; one += 1) {
      const [a, b] = [ring * around + one, ring * around + ((one + 1) % around)];
      index.push(a, b, a + around, b, b + around, a + around);
    }
  const last = (rings.length - 1) * around;
  for (let one = 1; one + 1 < around; one += 1) index.push(0, one + 1, one, last, last + one, last + one + 1);
  const shape = new BufferGeometry();
  shape.setAttribute("position", new Float32BufferAttribute(rings.flat(2), 3));
  shape.setIndex(index);
  shape.computeVertexNormals();
  return shape;
}

export function hull(sections: readonly Section[]): BufferGeometry {
  const soft = (value: number) => Math.sign(value) * Math.abs(value) ** SQUARE;
  return skin(
    sections.map(({ z, y = 0, w, h }) =>
      Array.from({ length: AROUND }, (_, index): Place => {
        const angle = (index / AROUND) * 2 * Math.PI;
        return [(soft(Math.cos(angle)) * w) / 2, y + (soft(Math.sin(angle)) * h) / 2, z];
      }),
    ),
  );
}

export function wing(ribs: readonly Rib[]): BufferGeometry {
  const below = PROFILE.slice(1, -1).toReversed();
  return skin(
    ribs.map(({ x, y = 0, z, chord, thick }) => [
      ...PROFILE.map(([along, up]): Place => [x, y + (up * thick) / 2, z + along * chord]),
      ...below.map(([along, up]): Place => [x, y - (up * thick) / 2, z + along * chord]),
    ]),
  );
}

/** Крило на обидва боки. */
export function wings(ribs: readonly Rib[]): BufferGeometry {
  return wing([
    ...ribs
      .slice(1)
      .toReversed()
      .map((rib) => ({ ...rib, x: -rib.x })),
    ...ribs,
  ]);
}

/** Балка від точки до точки. */
export function beam(from: Place, to: Place, thick: number, end = thick, sides = 6): BufferGeometry {
  const [a, b] = [new Vector3(...from), new Vector3(...to)];
  const way = b.clone().sub(a);
  const shape = new CylinderGeometry(end / 2, thick / 2, way.length(), sides);
  shape.applyQuaternion(new Quaternion().setFromUnitVectors(new Vector3(0, 1, 0), way.normalize()));
  const middle = a.add(b).multiplyScalar(0.5);
  return shape.translate(middle.x, middle.y, middle.z);
}

/** Лопаті гвинта. Вісь угору. */
export function rotor(radius: number, blades: number, turn: number, chord = 0.09): BufferGeometry[] {
  return Array.from({ length: blades }, (_, index) => {
    const angle = turn + (index / blades) * 2 * Math.PI;
    const thick = radius * 0.012;
    return wing([
      { x: radius * 0.06, z: -radius * chord * 0.4, chord: radius * chord * 0.9, thick },
      { x: radius * 0.35, z: -radius * chord * 0.5, chord: radius * chord * 1.2, thick },
      { x: radius * 0.98, z: -radius * chord * 0.35, chord: radius * chord * 0.7, thick: thick / 2 },
    ]).rotateY(angle);
  });
}

/** Коло, яке малює гвинт в оберті. */
export const disc = (radius: number): BufferGeometry => new CylinderGeometry(radius, radius, radius * 0.004, 40);

/** Чотиригранний стовп, що вужчає догори. */
export function column(from: number, to: number, wide: number, narrow: number): BufferGeometry {
  return beam([0, from, 0], [0, to, 0], wide * Math.SQRT2, narrow * Math.SQRT2, 4).rotateY(Math.PI / 4);
}

const MOST_LEVELS = 40; // секцій: перешкоду можуть зробити й дуже тонкою

interface Lattice {
  readonly from: number; // висота низу й верху
  readonly to: number;
  readonly wide: number; // сторона внизу й угорі
  readonly narrow: number;
  readonly bar: number; // товщина стійок
}

/** Ґратчаста вежа: чотири стійки, розпірки й діагоналі. Що вища, то більше секцій, а не довші балки. */
export function lattice({ from, to, wide, narrow, bar }: Lattice): BufferGeometry[] {
  const half = (y: number) => (wide + ((narrow - wide) * (y - from)) / (to - from)) / 2;
  const levels = [from];
  for (let y = from; y < to - 0.01; levels.push(y)) {
    const step = Math.max(half(y) * 2.8, (to - from) / MOST_LEVELS);
    y = y + step * 1.5 > to ? to : y + step; // останню секцію не лишаємо куцою
  }
  const corner = (y: number, side: number): Place => {
    const reach = half(y);
    return [side === 0 || side === 3 ? -reach : reach, y, side < 2 ? -reach : reach];
  };
  const sides = [0, 1, 2, 3];
  const parts = sides.map((side) => beam(corner(from, side), corner(to, side), bar, bar * 0.8, 5));
  for (const [index, low] of levels.entries()) {
    const high = levels[index + 1];
    if (high === undefined) break;
    for (const side of sides) {
      const next = (side + 1) % 4;
      parts.push(beam(corner(high, side), corner(high, next), bar * 0.65, bar * 0.65, 4));
      parts.push(beam(corner(low, side), corner(high, next), bar * 0.6, bar * 0.6, 4));
      parts.push(beam(corner(low, next), corner(high, side), bar * 0.6, bar * 0.6, 4));
    }
  }
  return parts;
}

export interface Paint {
  readonly color: string;
  readonly opacity?: number;
  readonly glow?: number; // скільки власного світла: щоб темний бік не зникав на темній карті
}

/** Складає частини однієї фарби в одну сітку: модель малюється кількома викликами, а не сотнею. */
export function assemble(parts: readonly (readonly [Paint, ...BufferGeometry[]])[]): Group {
  const byPaint = new Map<Paint, BufferGeometry[]>();
  for (const [paint, ...shapes] of parts) byPaint.set(paint, [...(byPaint.get(paint) ?? []), ...shapes]);
  const whole = new Group();
  for (const [{ color, opacity = 1, glow = 0 }, shapes] of byPaint) {
    const bare = shapes.map((shape) => {
      const loose = shape.index ? shape.toNonIndexed() : shape;
      loose.deleteAttribute("uv");
      return loose;
    });
    const see = opacity < 1 ? { transparent: true, opacity, depthWrite: false } : {};
    const light = { emissive: color, emissiveIntensity: glow };
    const material = new MeshStandardMaterial({ color, roughness: 0.55, ...light, ...see });
    whole.add(new Mesh(mergeGeometries(bare), material));
    for (const shape of [...shapes, ...bare]) shape.dispose();
  }
  return whole;
}
