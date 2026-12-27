// Перешкоди. Висоту й розмір задає сцена, тому ґрати будуються під них, а не розтягуються.

import { BoxGeometry, type BufferGeometry, CylinderGeometry, type Group, SphereGeometry } from "three";
import type { Obstacle } from "../../state";
import { assemble, beam, column, lattice, type Paint, type Place } from "./shapes";

export interface ObstaclePaints {
  readonly frame: Paint;
  readonly fill: Paint; // серцевина: без неї тонкі ґрати здалеку зникають
  readonly weight: Paint;
  readonly lamp: Paint; // вогник на верхівці
}

type Sizes = Pick<Obstacle, "top" | "bottom" | "radius">;
const box = ([w, h, d]: Place, [x, y, z]: Place): BufferGeometry => new BoxGeometry(w, h, d).translate(x, y, z);
const lamp = (radius: number, top: number) => new SphereGeometry(radius, 14, 10).translate(0, top - radius, 0);

export function tower({ top, bottom, radius }: Sizes, paint: ObstaclePaints): Group {
  const height = top - bottom;
  const neck = bottom + height * 0.84;
  const wide = radius * Math.SQRT2;
  const bar = Math.max(wide * 0.1, 0.3);
  return assemble([
    [
      paint.frame,
      ...lattice({ from: bottom, to: neck, wide, narrow: wide * 0.2, bar }),
      box([wide * 0.42, bar, wide * 0.42], [0, neck, 0]),
      beam([0, neck, 0], [0, top, 0], wide * 0.1, wide * 0.04, 8),
    ],
    [paint.fill, column(bottom, neck, wide, wide * 0.2)],
    [
      paint.weight,
      new CylinderGeometry(wide * 0.13, wide * 0.13, height * 0.05, 14).translate(0, neck + height * 0.05, 0),
    ],
    [paint.lamp, lamp(Math.max(wide * 0.11, 0.5), top)],
  ]);
}

/** Щогла зв'язку: тонкі ґрати й антени вгорі. */
export function mast({ top, bottom, radius }: Sizes, paint: ObstaclePaints): Group {
  const height = top - bottom;
  const wide = radius * 0.8;
  const neck = top - height * 0.08;
  const panels = [0, 1, 2].flatMap((side) =>
    [neck - height * 0.03, neck - height * 0.12].map((y) =>
      box([wide * 0.4, height * 0.06, wide * 0.2], [0, y, wide]).rotateY((side * 2 * Math.PI) / 3),
    ),
  );
  return assemble([
    [
      paint.frame,
      ...lattice({ from: bottom, to: neck, wide, narrow: wide * 0.8, bar: wide * 0.2 }),
      beam([0, neck, 0], [0, top, 0], wide * 0.16, wide * 0.08, 8),
      box([radius * 1.6, 0.5, radius * 1.6], [0, bottom + 0.25, 0]),
    ],
    [paint.fill, column(bottom, neck, wide, wide * 0.8)],
    [paint.weight, ...panels],
    [paint.lamp, lamp(Math.max(wide * 0.3, 0.4), top)],
  ]);
}

/** Баштовий кран. Радіус — виліт стріли. */
export function crane({ top, bottom, radius }: Sizes, paint: ObstaclePaints): Group {
  const wide = Math.min(Math.max(radius * 0.07, 1.6), 3);
  const head = Math.min((top - bottom) * 0.12, 9); // від стріли до верхівки
  const jib = top - head;
  const back = -radius * 0.32;
  const load = radius * 0.62; // де висить гак
  /** Ґрати лежать уздовж стріли. */
  const lying = (from: number, to: number, size: number, end: number) =>
    lattice({ from, to, wide: size, narrow: end, bar: wide * 0.15 }).map((part) =>
      part.rotateX(Math.PI / 2).translate(0, jib + wide * 0.5, 0),
    );
  const rope = (z: number) => beam([0, top, 0], [0, jib + wide, z], 0.14, 0.14, 4);
  return assemble([
    [
      paint.frame,
      ...lattice({ from: bottom, to: jib - wide * 0.4, wide, narrow: wide, bar: wide * 0.18 }),
      ...lattice({ from: jib + wide, to: top, wide: wide * 0.8, narrow: wide * 0.16, bar: wide * 0.15 }),
      ...lying(wide * 0.4, radius, wide * 0.8, wide * 0.45),
      ...lying(wide * 0.4, -back, wide * 0.8, wide * 0.8).map((part) => part.rotateY(Math.PI)),
      box([wide * 1.5, wide * 0.4, wide * 1.5], [0, jib - wide * 0.2, 0]),
    ],
    [
      paint.fill,
      column(bottom, jib - wide * 0.4, wide, wide),
      box([wide * 0.6, wide * 0.6, radius - back], [0, jib + wide * 0.5, (radius + back) / 2]),
    ],
    [
      paint.weight,
      box([wide * 1.1, wide * 1.6, wide * 1.6], [0, jib - wide * 0.1, back * 0.86]),
      box([wide * 0.9, wide * 1.1, wide * 1.1], [wide * 1.05, jib - wide * 0.4, wide * 0.7]),
      box([wide * 2.4, 0.6, wide * 2.4], [0, bottom + 0.3, 0]),
    ],
    [
      paint.frame,
      rope(radius * 0.5),
      rope(radius * 0.92),
      rope(back * 0.9),
      beam([0, jib, load], [0, jib - (jib - bottom) * 0.35, load], 0.16, 0.16, 4),
      box([wide * 0.8, wide * 0.3, wide * 0.8], [0, jib - wide * 0.1, load]),
      box([wide * 0.5, wide * 0.7, wide * 0.5], [0, jib - (jib - bottom) * 0.35, load]),
    ],
    [paint.lamp, lamp(Math.max(wide * 0.25, 0.4), top)],
  ]);
}
