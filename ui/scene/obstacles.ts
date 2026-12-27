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
  readonly #shown = new Map<string, Shown>();
  #obstacles: readonly Obstacle[] = [];

  constructor(world: Object3D, ground: Object3D) {
    this.#world = world;
    this.#ground = ground;
  }

  replace(obstacles: readonly Obstacle[]): void {
    if (obstacles === this.#obstacles) return;
    this.#obstacles = obstacles;
    const left = new Set(this.#shown.keys());
    for (const one of obstacles) {
      left.delete(one.id);
      if (!alike(this.#shown.get(one.id)?.obstacle, one)) {
        this.#remove(one.id);
        this.#shown.set(one.id, this.#create(one));
      }
      for (const part of this.#shown.get(one.id)?.parts ?? []) place(part.position, { ...one, altitude: 0 });
    }
    for (const id of left) this.#remove(id);
  }

  /** Ті, у які легко влучити променем від миші. */
  targets(): Object3D[] {
    return [...this.#shown.values()].flatMap(({ obstacle, parts }) => (isThin(obstacle) ? [] : parts.slice(0, 1)));
  }

  draw(selected: string | null, labels: Map<string, Label>): void {
    for (const one of this.#obstacles)
      labels.set(one.id, {
        at: { x: one.x, y: one.y, altitude: one.kind === "zone" ? (one.top + one.bottom) / 2 : one.top },
        gap: one.kind === "zone" ? 0 : 10,
        body: 0,
        weight: one.id === selected ? 100 : 5,
        must: one.id === selected,
        text: {
          name: objectName(one),
          number: text(one.kind === "zone" ? "up_to" : "metres", { value: one.top.toFixed(0) }),
          look: one.id === selected ? "thing selected" : "thing",
        },
      });
  }

  dispose(): void {
    for (const id of [...this.#shown.keys()]) this.#remove(id);
  }

  #create(obstacle: Obstacle): Shown {
    const body = obstacle.kind === "zone" ? volume(obstacle) : (obstacleModel(obstacle) ?? plain(obstacle));
    body.userData = { id: obstacle.id };
    this.#world.add(body);
    if (obstacle.kind === "zone") return { obstacle, parts: [body] };
    const print = footprint(obstacle.radius);
    this.#ground.add(print);
    return { obstacle, parts: [body, print] };
  }

  #remove(id: string): void {
    for (const part of this.#shown.get(id)?.parts ?? []) {
      part.removeFromParent();
      discard(part);
    }
    this.#shown.delete(id);
  }
}

interface Shown {
  readonly obstacle: Obstacle; // яким його намальовано: місце могло відтоді змінитися
  readonly parts: readonly Object3D[]; // перша — сам предмет
}

/** Та сама фігура, байдуже де. */
function alike(one: Obstacle | undefined, other: Obstacle): boolean {
  return one !== undefined && (["kind", "top", "bottom", "radius"] as const).every((part) => one[part] === other[part]);
}

/** Ґрати: променем між ними легко промахнутися, тому їх шукаємо за відстанню на екрані. */
export function isThin({ kind }: Obstacle): boolean {
  return kind === "tower" || kind === "mast" || kind === "crane";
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
