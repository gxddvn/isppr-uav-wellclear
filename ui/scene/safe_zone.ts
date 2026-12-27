// Безпечна відстань навколо апарата чи перешкоди: об'єм, у якому іншого бути не повинно.

import { CylinderGeometry, DoubleSide, Group, Mesh, MeshBasicMaterial, type Object3D, Plane, Vector3 } from "three";
import type { Level } from "../state";
import { place } from "./axes";
import type { Point } from "./eye";
import { edgeOf, fillOf } from "./levels";
import { Path, type PathPoint } from "./path";
import { release } from "./renderer";

const GROUND = new Plane(new Vector3(0, 1, 0), 0); // нижче землі зони немає
const SIDES = 72;

export interface Size {
  readonly radius: number;
  readonly height: number; // угору від середини і стільки ж униз
}

export class SafeZone {
  readonly #object = new Group();
  readonly #height: number;
  readonly #edges: readonly [Path, Path]; // верхній і нижній край
  readonly #fill = new MeshBasicMaterial({
    transparent: true,
    depthWrite: false,
    side: DoubleSide,
    clippingPlanes: [GROUND],
  });
  #level: Level | null = null;

  constructor(parent: Object3D, { radius, height }: Size) {
    this.#height = height;
    const wall = new Mesh(new CylinderGeometry(radius, radius, height * 2, SIDES, 1, true), this.#fill);
    const circle = ringOf(radius);
    this.#edges = [new Path(circle, edgeOf("calm")), new Path(circle, edgeOf("calm"))];
    this.#object.add(wall, ...this.#edges.map(({ object }) => object));
    parent.add(this.#object);
  }

  draw(at: Point, level: Level): void {
    place(this.#object.position, at);
    this.#edges[0].object.position.y = this.#height;
    this.#edges[1].object.position.y = Math.max(-this.#height, -at.altitude);
    if (level === this.#level) return;
    this.#level = level;
    for (const edge of this.#edges) edge.look(edgeOf(level));
    const { color, opacity } = fillOf(level);
    this.#fill.color.set(color);
    this.#fill.opacity = opacity;
  }

  show(shown: boolean): void {
    this.#object.visible = shown;
  }

  dispose(): void {
    this.#object.removeFromParent();
    for (const edge of this.#edges) edge.dispose();
    for (const part of this.#object.children) if (part instanceof Mesh) part.geometry.dispose();
    release(this.#fill);
  }
}

function ringOf(radius: number): PathPoint[] {
  return Array.from({ length: SIDES + 1 }, (_, index) => {
    const angle = (index / SIDES) * 2 * Math.PI;
    return { x: Math.cos(angle) * radius, y: Math.sin(angle) * radius, altitude: 0, time: 0, distance: angle * radius };
  });
}
