// Тимчасові моделі з простих фігур, у справжніх метрах і носом на північ. Справжні робить UW-SCN-003.

import {
  BoxGeometry,
  type BufferGeometry,
  ConeGeometry,
  CylinderGeometry,
  Group,
  Mesh,
  MeshLambertMaterial,
  type Object3D,
} from "three";
import type { Kind } from "../state";
import { colors } from "../theme";

type Place = readonly [number, number, number];

function group(...parts: Object3D[]): Group {
  const whole = new Group();
  whole.add(...parts);
  return whole;
}

function part(shape: BufferGeometry, color: string, [x, y, z]: Place): Mesh {
  const mesh = new Mesh(shape, new MeshLambertMaterial({ color }));
  mesh.position.set(x, y, z);
  return mesh;
}

function multirotor(size: number, color: string): Group {
  const arm = size / 2 / Math.SQRT2;
  const whole = group(part(new BoxGeometry(size * 0.3, size * 0.16, size * 0.5), color, [0, 0, 0]));
  for (const [x, z] of [
    [-arm, -arm],
    [arm, -arm],
    [-arm, arm],
    [arm, arm],
  ] as const) {
    whole.add(part(new CylinderGeometry(size * 0.2, size * 0.2, size * 0.02, 20), colors().steel, [x, size * 0.1, z]));
    const beam = part(new BoxGeometry(size * 0.05, size * 0.05, size / 2), color, [x / 2, size * 0.04, z / 2]);
    beam.rotation.y = Math.atan2(x, z);
    whole.add(beam);
  }
  return whole;
}

function winged(length: number, span: number, tail: number, color: string): Group {
  const body = new ConeGeometry(length * 0.07, length, 12).rotateX(-Math.PI / 2);
  return group(
    part(body, color, [0, 0, 0]),
    part(new BoxGeometry(span, length * 0.02, length * 0.2), color, [0, length * 0.05, -length * 0.05]),
    part(new BoxGeometry(tail, length * 0.02, length * 0.12), color, [0, 0, length * 0.44]),
    part(new BoxGeometry(length * 0.02, length * 0.18, length * 0.12), colors().main, [
      0,
      length * 0.09,
      length * 0.44,
    ]),
  );
}

function helicopter(length: number, color: string): Group {
  return group(
    part(new CylinderGeometry(length * 0.1, length * 0.08, length * 0.35, 12).rotateX(Math.PI / 2), color, [0, 0, 0]),
    part(new BoxGeometry(length * 0.04, length * 0.05, length * 0.5), color, [0, 0, length * 0.4]),
    part(new BoxGeometry(length * 0.02, length * 0.16, length * 0.1), colors().main, [0, length * 0.05, length * 0.6]),
    part(new BoxGeometry(length * 0.86, length * 0.01, length * 0.05), colors().steel, [0, length * 0.16, 0]),
    part(new BoxGeometry(length * 0.05, length * 0.01, length * 0.86), colors().steel, [0, length * 0.16, 0]),
  );
}

/** Найбільший розмір апарата, метри. */
export const SIZE: Record<Kind, number> = { quadcopter: 0.35, fpv: 0.25, wing: 3.3, plane: 11, helicopter: 11.7 };

const DRONE = () => colors().main;
const MANNED = () => colors().card;

const models: Record<Kind, () => Object3D> = {
  quadcopter: () => multirotor(SIZE.quadcopter, DRONE()),
  fpv: () => multirotor(SIZE.fpv, colors().steel),
  wing: () => winged(2.3, SIZE.wing, 0.9, DRONE()),
  plane: () => winged(8.3, SIZE.plane, 3.4, MANNED()),
  helicopter: () => helicopter(SIZE.helicopter, MANNED()),
};

export function aircraftModel(kind: Kind): Object3D {
  return models[kind]();
}
