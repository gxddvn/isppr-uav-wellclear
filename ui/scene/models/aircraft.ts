// Апарати: цивільні, у справжніх метрах. Пропорції — зі звичайних машин такого класу.

import { BoxGeometry, type BufferGeometry, ConeGeometry, CylinderGeometry, type Group, SphereGeometry } from "three";
import type { Kind } from "../../state";
import { assemble, beam, disc, hull, type Paint, type Place, rotor, wing, wings } from "./shapes";

/** Найбільший розмір апарата, метри. */
export const SIZE: Record<Kind, number> = { quadcopter: 0.35, fpv: 0.25, wing: 3.3, plane: 11, helicopter: 11.7 };

export interface Paints {
  readonly drone: Paint;
  readonly white: Paint;
  readonly dark: Paint;
  readonly metal: Paint;
  readonly glass: Paint;
  readonly accent: Paint; // хвости й смуги пілотованих
  readonly air: Paint; // розмиті гвинти дронів
  readonly spin: Paint; // і пілотованих
}

const box = ([w, h, d]: Place, [x, y, z]: Place): BufferGeometry => new BoxGeometry(w, h, d).translate(x, y, z);
const ball = (radius: number, [x, y, z]: Place): BufferGeometry =>
  new SphereGeometry(radius, 16, 12).translate(x, y, z);
const drum = (radius: number, height: number, [x, y, z]: Place): BufferGeometry =>
  new CylinderGeometry(radius, radius, height, 20).translate(x, y, z);
const CORNERS = [
  [-1, -1],
  [1, -1],
  [1, 1],
  [-1, 1],
] as const;

function quadcopter(paint: Paints): Group {
  const s = SIZE.quadcopter;
  const parts: [Paint, ...BufferGeometry[]][] = [
    [
      paint.drone,
      hull([
        { z: -0.27 * s, y: 0.005 * s, w: 0.12 * s, h: 0.07 * s },
        { z: -0.22 * s, y: 0.01 * s, w: 0.21 * s, h: 0.14 * s },
        { z: -0.05 * s, y: 0.015 * s, w: 0.27 * s, h: 0.19 * s },
        { z: 0.16 * s, y: 0.01 * s, w: 0.24 * s, h: 0.17 * s },
        { z: 0.27 * s, y: 0, w: 0.13 * s, h: 0.09 * s },
      ]),
    ],
    [
      paint.dark,
      hull([
        { z: -0.12 * s, y: 0.095 * s, w: 0.09 * s, h: 0.02 * s },
        { z: -0.06 * s, y: 0.11 * s, w: 0.17 * s, h: 0.05 * s },
        { z: 0.17 * s, y: 0.095 * s, w: 0.15 * s, h: 0.05 * s },
        { z: 0.21 * s, y: 0.075 * s, w: 0.09 * s, h: 0.02 * s },
      ]),
      ball(0.06 * s, [0, -0.045 * s, -0.25 * s]),
    ],
    [
      paint.glass,
      drum(0.032 * s, 0.07 * s, [0, 0, 0])
        .rotateX(Math.PI / 2)
        .translate(0, -0.045 * s, -0.285 * s),
    ],
  ];
  for (const [x, z] of CORNERS) {
    const motor: Place = [x * 0.3 * s, 0.045 * s, z * 0.27 * s];
    parts.push([
      paint.drone,
      beam([x * 0.07 * s, 0.01 * s, z * 0.13 * s], motor, 0.085 * s, 0.06 * s, 10),
      drum(0.046 * s, 0.06 * s, motor),
    ]);
    parts.push([
      paint.dark,
      drum(0.042 * s, 0.035 * s, [motor[0], 0.085 * s, motor[2]]),
      beam([motor[0], 0.03 * s, motor[2]], [motor[0] * 1.06, -0.1 * s, motor[2] * 1.04], 0.04 * s, 0.025 * s),
    ]);
    const blades = rotor(0.2 * s, 2, 0.6 + x * 0.5 + z, 0.17);
    parts.push([paint.air, ...[disc(0.2 * s), ...blades].map((one) => one.translate(motor[0], 0.11 * s, motor[2]))]);
  }
  return assemble(parts);
}

function fpv(paint: Paints): Group {
  const s = SIZE.fpv;
  const parts: [Paint, ...BufferGeometry[]][] = [
    [
      paint.dark,
      box([0.19 * s, 0.025 * s, 0.46 * s], [0, 0, 0]),
      box([0.16 * s, 0.02 * s, 0.4 * s], [0, 0.12 * s, 0.01 * s]),
      beam([0, 0.12 * s, 0.2 * s], [0, 0.34 * s, 0.29 * s], 0.018 * s),
    ],
    [
      paint.metal,
      ball(0.035 * s, [0, 0.35 * s, 0.295 * s]),
      box([0.1 * s, 0.07 * s, 0.12 * s], [0, 0.055 * s, 0.05 * s]),
    ],
    [
      paint.drone,
      hull([
        { z: -0.15 * s, y: 0.19 * s, w: 0.12 * s, h: 0.1 * s },
        { z: -0.13 * s, y: 0.19 * s, w: 0.15 * s, h: 0.12 * s },
        { z: 0.15 * s, y: 0.19 * s, w: 0.15 * s, h: 0.12 * s },
        { z: 0.17 * s, y: 0.19 * s, w: 0.12 * s, h: 0.1 * s },
      ]),
      box([0.13 * s, 0.11 * s, 0.09 * s], [0, 0.06 * s, -0.21 * s]),
    ],
    [
      paint.glass,
      drum(0.035 * s, 0.07 * s, [0, 0, 0])
        .rotateX(Math.PI / 2 - 0.4)
        .translate(0, 0.075 * s, -0.27 * s),
    ],
  ];
  for (const [x, z] of CORNERS) {
    const motor: Place = [x * 0.29 * s, 0.03 * s, z * 0.29 * s];
    parts.push([
      paint.dark,
      beam([x * 0.05 * s, 0, z * 0.1 * s], [motor[0], 0, motor[2]], 0.11 * s, 0.09 * s, 4),
      beam([x * 0.07 * s, 0, z * 0.17 * s], [x * 0.07 * s, 0.12 * s, z * 0.17 * s], 0.02 * s),
    ]);
    parts.push([paint.drone, drum(0.058 * s, 0.08 * s, motor)]);
    const blades = rotor(0.21 * s, 3, x * 0.4 + z, 0.19);
    parts.push([paint.air, ...[disc(0.21 * s), ...blades].map((one) => one.translate(motor[0], 0.1 * s, motor[2]))]);
  }
  return assemble(parts);
}

/** Літаюче крило, як у дронів, що знімають поля. */
function wingDrone(paint: Paints): Group {
  const root = { x: 0.32, z: -0.42, chord: 1.02, thick: 0.141 };
  const tip = { x: 1.6, y: 0.06, z: 0.5, chord: 0.42, thick: 0.05 };
  const winglet = (side: number) =>
    wing([
      { x: 0, z: 0.5, chord: 0.44, thick: 0.045 },
      { x: 0.44, z: 0.78, chord: 0.24, thick: 0.03 },
    ])
      .rotateZ(Math.PI / 2 - side * 0.12)
      .translate(side * 1.6, 0.06, 0);
  return assemble([
    [
      paint.white,
      wings([
        { x: 0, z: -0.6, chord: 1.25, thick: 0.2 },
        { x: 0.32, z: -0.42, chord: 1.02, thick: 0.14 },
      ]),
      hull([
        { z: -1.02, y: 0.01, w: 0.06, h: 0.05 },
        { z: -0.94, y: 0.02, w: 0.2, h: 0.17 },
        { z: -0.62, y: 0.04, w: 0.33, h: 0.28 },
        { z: 0.1, y: 0.05, w: 0.32, h: 0.28 },
        { z: 0.62, y: 0.05, w: 0.13, h: 0.13 },
      ]),
    ],
    [
      paint.drone,
      wing([root, tip]),
      wing([
        { ...tip, x: -tip.x },
        { ...root, x: -root.x },
      ]),
      winglet(1),
      winglet(-1),
      hull([
        { z: -0.8, y: 0.12, w: 0.14, h: 0.1 },
        { z: -0.5, y: 0.17, w: 0.2, h: 0.1 },
        { z: 0.2, y: 0.17, w: 0.18, h: 0.1 },
        { z: 0.55, y: 0.1, w: 0.08, h: 0.06 },
      ]),
    ],
    [
      paint.dark,
      ball(0.09, [0, -0.1, -0.6]),
      drum(0.06, 0.12, [0, 0, 0])
        .rotateX(Math.PI / 2)
        .translate(0, 0.05, 0.68),
      ...rotor(0.32, 2, 0.5, 0.15).map((blade) => blade.rotateX(Math.PI / 2).translate(0, 0.05, 0.75)),
    ],
    [
      paint.spin,
      disc(0.32)
        .rotateX(Math.PI / 2)
        .translate(0, 0.05, 0.75),
    ],
  ]);
}

/** Чотиримісний високоплан: фюзеляж 8,3 м, розмах 11 м. */
function plane(paint: Paints): Group {
  const fin = wing([
    { x: 0, z: 3.05, chord: 1.6, thick: 0.14 },
    { x: 0.35, z: 3.45, chord: 1.2, thick: 0.13 },
    { x: 1.55, z: 4.05, chord: 0.7, thick: 0.08 },
  ])
    .rotateZ(Math.PI / 2)
    .translate(0, 0.45, 0);
  const wheel = (x: number, z: number) =>
    drum(0.22, 0.14, [0, 0, 0])
      .rotateZ(Math.PI / 2)
      .translate(x, -1.2, z);
  return assemble([
    [
      paint.white,
      hull([
        { z: -3.3, y: -0.02, w: 0.7, h: 0.66 },
        { z: -3.15, y: -0.02, w: 0.96, h: 0.9 },
        { z: -2, y: 0, w: 1.08, h: 1.08 },
        { z: -1.4, y: 0.05, w: 1.14, h: 1.2 },
        { z: -0.6, y: 0.3, w: 1.16, h: 1.68 },
        { z: 0.7, y: 0.3, w: 1.12, h: 1.62 },
        { z: 1.9, y: 0.25, w: 0.8, h: 1.05 },
        { z: 4.6, y: 0.4, w: 0.16, h: 0.36 },
      ]),
      wings([
        { x: 0, y: 1.13, z: -0.85, chord: 1.62, thick: 0.2 },
        { x: 2.6, y: 1.18, z: -0.85, chord: 1.62, thick: 0.19 },
        { x: 5.4, y: 1.26, z: -0.62, chord: 1.12, thick: 0.11 },
        { x: 5.5, y: 1.27, z: -0.5, chord: 0.86, thick: 0.05 },
      ]),
      wings([
        { x: 0, y: 0.42, z: 3.55, chord: 1, thick: 0.1 },
        { x: 1.7, y: 0.42, z: 3.8, chord: 0.7, thick: 0.06 },
      ]),
      beam([0.5, -0.35, -0.15], [2.6, 1.1, -0.15], 0.09),
      beam([-0.5, -0.35, -0.15], [-2.6, 1.1, -0.15], 0.09),
    ],
    [
      paint.glass,
      hull([
        { z: -1.66, y: 0.6, w: 0.9, h: 0.12 },
        { z: -1.2, y: 0.68, w: 1.08, h: 0.5 },
        { z: -0.7, y: 0.74, w: 1.2, h: 0.72 },
        { z: 0.75, y: 0.72, w: 1.16, h: 0.62 },
        { z: 1.6, y: 0.62, w: 0.9, h: 0.3 },
      ]),
    ],
    [
      paint.accent,
      fin,
      hull([
        { z: -3.17, y: -0.02, w: 0.98, h: 0.2 },
        { z: -2, y: 0, w: 1.12, h: 0.22 },
        { z: -0.6, y: 0.12, w: 1.2, h: 0.2 },
        { z: 0.7, y: 0.16, w: 1.16, h: 0.16 },
        { z: 1.9, y: 0.25, w: 0.83, h: 0.12 },
        { z: 4.5, y: 0.4, w: 0.19, h: 0.05 },
      ]),
      new ConeGeometry(0.2, 0.42, 20).rotateX(-Math.PI / 2).translate(0, -0.02, -3.5),
    ],
    [
      paint.dark,
      wheel(1.25, 0.25),
      wheel(-1.25, 0.25),
      wheel(0, -2.5),
      ...rotor(0.95, 2, 0.5, 0.14).map((blade) => blade.rotateX(Math.PI / 2).translate(0, -0.02, -3.42)),
    ],
    [
      paint.metal,
      beam([0.35, -0.5, 0.15], [1.2, -1.15, 0.25], 0.11, 0.08),
      beam([-0.35, -0.5, 0.15], [-1.2, -1.15, 0.25], 0.11, 0.08),
      beam([0, -0.4, -2.45], [0, -1.15, -2.5], 0.09),
    ],
    [
      paint.spin,
      disc(0.95)
        .rotateX(Math.PI / 2)
        .translate(0, -0.02, -3.42),
    ],
  ]);
}

/** Легкий чотиримісний гелікоптер: гвинт 10 м, уся довжина 11,7 м. */
function helicopter(paint: Paints): Group {
  const skid = (side: number) => [
    beam([side * 1.08, -1.4, -1.5], [side * 1.08, -1.4, 1.5], 0.09),
    beam([side * 1.08, -1.4, -1.5], [side * 1.08, -1.2, -1.85], 0.09, 0.07),
    beam([side * 0.4, -0.65, -0.75], [side * 1.08, -1.4, -0.85], 0.08),
    beam([side * 0.4, -0.65, 0.65], [side * 1.08, -1.4, 0.75], 0.08),
  ];
  const fin = (up: number, height: number) =>
    wing([
      { x: 0, z: 5.35, chord: 0.8, thick: 0.1 },
      { x: height, z: 5.85, chord: 0.5, thick: 0.05 },
    ])
      .rotateZ((up * Math.PI) / 2)
      .translate(0, 0.42, 0);
  return assemble([
    [
      paint.white,
      hull([
        { z: -2.15, y: -0.35, w: 0.4, h: 0.35 },
        { z: -1.85, y: -0.3, w: 0.95, h: 0.75 },
        { z: -1.1, y: -0.12, w: 1.32, h: 1.25 },
        { z: -0.1, y: 0, w: 1.38, h: 1.5 },
        { z: 0.7, y: 0.08, w: 1.14, h: 1.3 },
        { z: 1.4, y: 0.32, w: 0.56, h: 0.68 },
        { z: 1.9, y: 0.42, w: 0.36, h: 0.38 },
        { z: 6.1, y: 0.44, w: 0.17, h: 0.18 },
      ]),
      hull([
        { z: -0.6, y: 0.85, w: 0.3, h: 0.3 },
        { z: -0.2, y: 0.95, w: 0.42, h: 0.6 },
        { z: 0.45, y: 0.95, w: 0.4, h: 0.6 },
        { z: 1.3, y: 0.6, w: 0.2, h: 0.3 },
      ]),
    ],
    [
      paint.glass,
      hull([
        { z: -2.12, y: -0.12, w: 0.55, h: 0.3 },
        { z: -1.8, y: 0.02, w: 1.02, h: 0.74 },
        { z: -1.1, y: 0.2, w: 1.38, h: 0.92 },
        { z: -0.1, y: 0.28, w: 1.43, h: 0.82 },
        { z: 0.45, y: 0.3, w: 1.24, h: 0.6 },
      ]),
    ],
    [
      paint.accent,
      fin(1, 1.05),
      fin(-1, 0.75),
      wings([
        { x: 0, y: 0.44, z: 4.75, chord: 0.45, thick: 0.05 },
        { x: 0.75, y: 0.44, z: 4.85, chord: 0.32, thick: 0.03 },
      ]),
      hull([
        { z: -1.9, y: -0.42, w: 0.96, h: 0.12 },
        { z: -1.1, y: -0.38, w: 1.33, h: 0.2 },
        { z: -0.1, y: -0.28, w: 1.41, h: 0.2 },
        { z: 0.7, y: -0.1, w: 1.17, h: 0.18 },
        { z: 1.4, y: 0.25, w: 0.6, h: 0.12 },
      ]),
    ],
    [
      paint.dark,
      beam([0, 1.1, 0.05], [0, 1.85, 0.05], 0.16, 0.12, 12),
      drum(0.24, 0.14, [0, 1.84, 0.05]),
      ...rotor(5, 2, 0.62, 0.055).map((blade) => blade.translate(0, 1.88, 0.05)),
      ...rotor(0.72, 2, 0.9, 0.16).map((blade) => blade.rotateZ(Math.PI / 2).translate(0.2, 0.5, 5.95)),
    ],
    [paint.metal, ...skid(1), ...skid(-1)],
    [
      paint.spin,
      disc(5).translate(0, 1.88, 0.05),
      disc(0.72)
        .rotateZ(Math.PI / 2)
        .translate(0.2, 0.5, 5.95),
    ],
  ]);
}

const models: Record<Kind, (paint: Paints) => Group> = {
  quadcopter,
  fpv,
  wing: wingDrone,
  plane,
  helicopter,
};

export function aircraft(kind: Kind, paint: Paints): Group {
  return models[kind](paint);
}
