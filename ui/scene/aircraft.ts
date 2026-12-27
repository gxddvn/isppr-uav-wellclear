// Апарати: модель, тінь під нею, стійка до землі й підпис.

import type { Object3D } from "three";
import {
  BufferGeometry,
  Group,
  Line,
  LineDashedMaterial,
  Mesh,
  MeshBasicMaterial,
  SphereGeometry,
  Vector3,
} from "three";
import type { Aircraft, AircraftNow, Kind } from "../state";
import { objectName, text } from "../texts";
import { colors } from "../theme";
import { heading, place } from "./axes";
import { discard } from "./discard";
import type { Label } from "./labels";
import { aircraftModel, SIZE } from "./models";
import { release } from "./renderer";
import { shadowMaterial, shadowOf } from "./shadow";

// Квадрокоптер завширшки 35 см за кілометр не видно взагалі, тому здалеку модель більша за справжню: не менша за
// стільки точок екрана
const SMALLEST: Record<Kind, number> = { quadcopter: 64, fpv: 60, wing: 72, plane: 84, helicopter: 88 };
const CLICK = 30; // точок екрана навколо апарата, куди ще можна влучити
const DRONES: readonly Kind[] = ["quadcopter", "fpv", "wing"];

interface Shown {
  aircraft: Aircraft;
  readonly body: Group; // у центрі апарата, збільшена
  readonly turned: Group; // модель за курсом
  readonly shadow: Object3D;
  readonly pole: Line<BufferGeometry, LineDashedMaterial>;
  readonly target: Mesh<BufferGeometry, MeshBasicMaterial>;
}

export interface Look {
  readonly selected: string | null;
  /** Скільки метрів в одній точці екрана біля цього місця. */
  perPixel(at: Vector3): number;
}

export class AircraftLayer {
  readonly #world: Object3D;
  readonly #ground: Object3D; // де лежать тіні
  readonly #shown = new Map<string, Shown>();
  readonly #shadow = shadowMaterial();
  #aircraft: readonly Aircraft[] = [];

  constructor(world: Object3D, ground: Object3D) {
    this.#world = world;
    this.#ground = ground;
  }

  /** Кого показувати. Викликати можна щокадру: без змін нічого не робить. */
  replace(aircraft: readonly Aircraft[]): void {
    if (aircraft === this.#aircraft) return;
    this.#aircraft = aircraft;
    const left = new Set(this.#shown.keys());
    for (const one of aircraft) {
      left.delete(one.id);
      const shown = this.#shown.get(one.id);
      if (shown?.aircraft.kind === one.kind) shown.aircraft = one;
      else {
        this.#remove(one.id);
        this.#shown.set(one.id, this.#create(one));
      }
    }
    for (const id of left) this.#remove(id);
  }

  draw(now: readonly AircraftNow[], look: Look, labels: Map<string, Label>): void {
    for (const one of now) {
      const shown = this.#shown.get(one.id);
      if (!shown) continue;
      const { aircraft, body, turned, shadow, pole, target } = shown;
      place(body.position, one);
      const metres = look.perPixel(body.position);
      const scale = Math.max(1, (SMALLEST[aircraft.kind] * metres) / SIZE[aircraft.kind]);
      body.scale.setScalar(scale);
      turned.rotation.y = heading(one.course);
      shadow.position.set(body.position.x, 0, body.position.z);
      shadow.scale.set(scale, 0, scale);
      shadow.rotation.y = turned.rotation.y;
      pole.position.copy(body.position);
      pole.scale.y = Math.max(one.altitude, 0.01);
      pole.material.scale = Math.max(one.altitude, 0.01) / (metres * 2); // штрихи однакові на будь-якій відстані
      target.position.copy(body.position);
      target.scale.setScalar(Math.max((SIZE[aircraft.kind] / 2) * 1.2, CLICK * metres));
      const selected = one.id === look.selected;
      const drone = DRONES.includes(aircraft.kind);
      labels.set(one.id, {
        at: one,
        gap: 30,
        body: 24,
        weight: (selected ? 100 : 0) + (one.level === "calm" ? 0 : 50) + (drone ? 10 : 0),
        must: true,
        text: {
          name: objectName(aircraft),
          number: text("metres", { value: one.altitude.toFixed(0) }),
          look: `${drone ? "drone" : ""} ${selected ? "selected" : ""} ${one.level}`,
        },
      });
    }
  }

  /** Невидимі кулі навколо апаратів, у які влучає промінь від миші. */
  targets(): Object3D[] {
    return [...this.#shown.values()].map(({ target }) => target);
  }

  dispose(): void {
    for (const id of [...this.#shown.keys()]) this.#remove(id);
    release(this.#shadow);
  }

  #create(aircraft: Aircraft): Shown {
    const model = aircraftModel(aircraft.kind);
    const turned = new Group().add(model);
    const body = new Group().add(turned);
    const shadow = shadowOf(model, this.#shadow);
    const material = new LineDashedMaterial({ color: colors().ground, dashSize: 3, gapSize: 2 });
    const pole = new Line(new BufferGeometry().setFromPoints([new Vector3(), new Vector3(0, -1, 0)]), material);
    pole.computeLineDistances();
    const target = new Mesh(new SphereGeometry(1, 12, 8), new MeshBasicMaterial({ visible: false }));
    target.userData = { id: aircraft.id };
    this.#world.add(body, pole, target);
    this.#ground.add(shadow);
    return { aircraft, body, turned, shadow, pole, target };
  }

  #remove(id: string): void {
    const shown = this.#shown.get(id);
    if (!shown) return;
    const { body, shadow, pole, target } = shown;
    this.#world.remove(body, pole, target);
    this.#ground.remove(shadow);
    for (const part of [body, pole, target]) discard(part);
    this.#shown.delete(id);
  }
}
