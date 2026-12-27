// Перешкоди й заборонені зони.

import {
  BufferGeometry,
  CircleGeometry,
  CylinderGeometry,
  DoubleSide,
  Group,
  LineBasicMaterial,
  LineLoop,
  Mesh,
  MeshBasicMaterial,
  MeshLambertMaterial,
  type Object3D,
  SphereGeometry,
  Vector3,
} from "three";
import type { Obstacle } from "../state";
import { objectName, text } from "../texts";
import { colors } from "../theme";
import { place } from "./axes";
import { ORDER } from "./backdrop";
import { discard } from "./discard";
import type { Label } from "./labels";
import { obstacleModel } from "./models";
import { shadowMaterial } from "./shadow";

const SEEN_THROUGH = { side: 0.14, top: 0.24 };

export class ObstacleLayer {
  readonly #world: Object3D;
  readonly #ground: Object3D;
  #shown: Object3D[] = [];
  #obstacles: readonly Obstacle[] = [];

  constructor(world: Object3D, ground: Object3D) {
    this.#world = world;
    this.#ground = ground;
  }

  replace(obstacles: readonly Obstacle[]): void {
    if (obstacles === this.#obstacles) return;
    this.dispose();
    this.#obstacles = obstacles;
    for (const one of obstacles) {
      if (one.kind === "zone") this.#put(volume(one), one, this.#world);
      else {
        this.#put(obstacleModel(one) ?? plain(one), one, this.#world);
        this.#put(footprint(one.radius), one, this.#ground);
      }
    }
  }

  draw(labels: Map<string, Label>): void {
    for (const one of this.#obstacles)
      labels.set(one.id, {
        at: { x: one.x, y: one.y, altitude: one.kind === "zone" ? (one.top + one.bottom) / 2 : one.top },
        gap: one.kind === "zone" ? 0 : 10,
        body: 0,
        weight: 5,
        must: false,
        text: {
          name: objectName(one),
          number: text(one.kind === "zone" ? "up_to" : "metres", { value: one.top.toFixed(0) }),
          look: "thing",
        },
      });
  }

  dispose(): void {
    for (const one of this.#shown) {
      one.removeFromParent();
      discard(one);
    }
    this.#shown = [];
  }

  #put(shape: Object3D, { x, y }: Obstacle, parent: Object3D): void {
    place(shape.position, { x, y, altitude: 0 });
    parent.add(shape);
    this.#shown.push(shape);
  }
}

/** Слід на землі: скільки місця займає перешкода, у крана — куди сягає стріла. */
function footprint(radius: number): Mesh {
  const print = new Mesh(new CircleGeometry(radius, 64).rotateX(-Math.PI / 2), shadowMaterial());
  print.renderOrder = ORDER.shadows;
  return print;
}

function plain(obstacle: Obstacle): Group {
  const { kind, top, bottom, radius } = obstacle;
  const shape =
    kind === "sphere" ? new SphereGeometry(radius, 32, 20) : new CylinderGeometry(radius, radius, top - bottom, 32);
  const body = new Mesh(shape, new MeshLambertMaterial({ color: colors().steel }));
  body.position.y = (top + bottom) / 2;
  return new Group().add(body);
}

/** Напівпрозорий об'єм: крізь нього видно все, що за ним. */
export function volume({ top, bottom, radius }: Pick<Obstacle, "top" | "bottom" | "radius">): Group {
  const color = colors().zone;
  const see = (opacity: number) =>
    new MeshBasicMaterial({ color, opacity, transparent: true, depthWrite: false, side: DoubleSide });
  const side = new Mesh(new CylinderGeometry(radius, radius, top - bottom, 64, 1, true), see(SEEN_THROUGH.side));
  side.position.y = (top + bottom) / 2;
  const lid = new Mesh(new CylinderGeometry(radius, radius, 0, 64), see(SEEN_THROUGH.top / 2));
  lid.position.y = top;
  const rings = [bottom, top].map((height) => {
    const points = Array.from({ length: 96 }, (_, index) => {
      const angle = (index / 96) * 2 * Math.PI;
      return new Vector3(Math.cos(angle) * radius, height, Math.sin(angle) * radius);
    });
    return new LineLoop(new BufferGeometry().setFromPoints(points), new LineBasicMaterial({ color }));
  });
  return new Group().add(side, lid, ...rings);
}
