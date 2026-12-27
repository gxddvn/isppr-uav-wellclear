// Правки мишею: пересунути, підняти, повернути, змінити розмір і поставити нове зі списку.
//
// Доки тягнуть, міняється лише картинка. Програма дізнається все одним разом, коли відпустять: тому це одна дія, і
// «Скасувати» повертає її цілою.

import type { Object3D } from "three";
import {
  type Aircraft,
  type AircraftNow,
  HIGHEST,
  isAircraft,
  NEW_ALTITUDE,
  NEW_SIZE,
  type Obstacle,
  objectOf,
  type Store,
  WIDEST,
} from "../state";
import { text } from "../texts";
import { colors } from "../theme";
import { ORDER } from "./backdrop";
import { type Eye, near, type Pixel, type Point, type Screen } from "./eye";
import { ahead, courseTo, perPixel, risePerPixel, snapped } from "./grips";
import type { Label } from "./labels";
import { Path, type PathPoint } from "./path";

const GHOST = "ghost"; // те, що несуть зі списку: на сцені його ще немає
const REACH = 18; // точок екрана навколо ручки, куди ще можна влучити
const HANDLE = { height: { x: 0, y: -64 }, beside: { x: -52, y: -46 }, top: { x: 0, y: -34 }, course: 78 }; // точок екрана від предмета
const TIGHT = 34; // ближче дві ручки закривали б одна одну
const NEAR_EDGE = 60; // ближче до правого краю стоять кнопки камери, точок екрана
const RING = 44; // коло під тим, що несуть: не менше за стільки точок екрана
const AHEAD_S = 60; // стільки секунд шляху показуємо, доки тягнуть апарат без маршруту

/** Те, що людина тримає мишею. */
export interface Grip {
  move(to: Pixel): void;
  drop(): void;
  cancel(): void;
}

/** Звідки дивиться камера і що під курсором. */
export interface Sight {
  readonly eye: Eye;
  readonly screen: Screen;
  readonly cursor: Pixel | null;
  onScreen(at: Point): Pixel | null;
}

type Change = Partial<Record<"x" | "y" | "altitude" | "course" | "top" | "radius", number>>;

interface Draft {
  readonly id: string;
  readonly change: Change;
}

interface Handle {
  readonly kind: "height" | "course" | "size";
  readonly at: Point;
  readonly shift: Pixel; // точок екрана від цього місця
  readonly pixel: Pixel | null;
}

export class Editing {
  readonly #store: Store;
  readonly #line: Path; // куди полетить те, що тягнуть. Справжній шлях програма дасть, коли відпустять
  readonly #ring: Path;
  #draft: Draft | null = null;
  #handles: readonly Handle[] = [];
  #sight: Sight | null = null;
  #aircraft: Made<Aircraft> = { from: [], with: null, all: [] };
  #obstacles: Made<Obstacle> = { from: [], with: null, all: [] };

  constructor(store: Store, world: Object3D, ground: Object3D) {
    this.#store = store;
    const { route, advice } = colors();
    this.#line = new Path([], { color: route, width: 3, dash: [9, 7] }).addTo(world);
    this.#ring = new Path([], { color: advice, width: 2.5, dash: [7, 5] }, ORDER.shadows).addTo(ground);
    this.#ring.object.material.depthTest = false;
  }

  /** Чи можна зараз правити. */
  get active(): boolean {
    const { mode, frame } = this.#store.state();
    return mode === "edit" && frame !== null && frame.state !== "flying";
  }

  /** Чий маршрут зараз тягнуть: старої лінії не показуємо. */
  get moving(): string | null {
    return this.#draft?.id ?? null;
  }

  look(sight: Sight): void {
    this.#sight = sight;
  }

  /** Апарати разом із тим, що несуть. */
  aircraft(all: readonly Aircraft[]): readonly Aircraft[] {
    const { carried } = this.#store.state();
    const kind = carried && isAircraft(carried.kind) && this.#carriedAt() ? carried.kind : null;
    if (this.#aircraft.from === all && this.#aircraft.with === kind) return this.#aircraft.all;
    const start = { x: 0, y: 0, altitude: 0, course: 0 };
    const ghost = kind && {
      id: GHOST,
      kind,
      number: 0,
      start,
      speed: 0,
      route: [],
      at_end: "ahead" as const,
      name: "",
    };
    this.#aircraft = { from: all, with: kind, all: ghost ? [...all, ghost] : all };
    return this.#aircraft.all;
  }

  /** Де вони зараз, якщо когось тягнуть. */
  places(now: readonly AircraftNow[]): readonly AircraftNow[] {
    const { carried } = this.#store.state();
    const draft = this.#draft;
    const placed = draft ? now.map((one) => (one.id === draft.id ? { ...one, ...draft.change } : one)) : now;
    const at = this.#carriedAt();
    if (!at || !carried || !isAircraft(carried.kind)) return placed;
    const ghost = { id: GHOST, ...at, min_altitude: 0, course: 0, speed: 0, level: "calm" as const };
    return [...placed, ghost];
  }

  obstacles(all: readonly Obstacle[]): readonly Obstacle[] {
    const { carried } = this.#store.state();
    const at = this.#carriedAt();
    const ghost =
      at && carried && !isAircraft(carried.kind)
        ? { id: GHOST, kind: carried.kind, number: 0, bottom: 0, name: "", ...NEW_SIZE[carried.kind], x: at.x, y: at.y }
        : null;
    const changed = this.#draft ?? ghost;
    if (this.#obstacles.from === all && this.#obstacles.with === changed) return this.#obstacles.all;
    const draft = this.#draft;
    const placed = draft ? all.map((one) => (one.id === draft.id ? { ...one, ...draft.change } : one)) : all;
    this.#obstacles = { from: all, with: changed, all: ghost ? [...placed, ghost] : placed };
    return this.#obstacles.all;
  }

  /** Ручки біля вибраного, коло під тим, що несуть, і лінія за тим, що тягнуть. */
  draw(now: readonly AircraftNow[], obstacles: readonly Obstacle[], labels: Map<string, Label>): void {
    this.#handles = this.active ? this.#handlesOf(now, obstacles) : [];
    for (const { kind, at, shift } of this.#handles)
      labels.set(`handle ${kind}`, {
        ...{ at, shift, gap: 14, body: 13, weight: 90, must: false },
        spot: `handle ${kind}`,
        text: { name: "", number: this.#draft ? this.#told(kind) : "", look: "bare" },
      });
    this.#drawCarried(labels);
    this.#drawLine(now);
  }

  /** За що взялися в цій точці екрана. null — ні за що, хай рухається карта. */
  grab(at: Pixel, under: string | null): Grip | null {
    if (!this.active || this.#store.state().carried) return null;
    const handle = this.#handles.find(({ pixel }) => apart(pixel, at) <= REACH);
    const { selected } = this.#store.state();
    if (handle && selected) return this.#byHandle(selected, handle, at);
    return under ? this.#byBody(under, at) : null;
  }

  /** Відпустили або клацнули над картою, а в руках щось зі списку. Каже, чи було що ставити. */
  put(at: Pixel): boolean {
    const { carried } = this.#store.state();
    const place = carried && this.#under(at, altitudeOf(carried.kind));
    if (!place) return false;
    this.#store.put(carried.kind, place);
    return true;
  }

  /** Який курсор показати над цією точкою. null — вирішує сцена. */
  cursorAt(at: Pixel): string | null {
    const handle = this.#handles.find(({ pixel }) => apart(pixel, at) <= REACH);
    if (this.#store.state().carried) return "copy";
    return handle ? { height: "ns-resize", course: "crosshair", size: "ew-resize" }[handle.kind] : null;
  }

  dispose(): void {
    this.#line.dispose();
    this.#ring.dispose();
  }

  // --- що й куди тягнуть ---
  #byBody(id: string, at: Pixel): Grip | null {
    const object = objectOf(this.#store.state(), id);
    if (!object) return null;
    const { selected } = this.#store.state();
    // Зона завбільшки з пів екрана: доки її не вибрали, під курсором лишається карта
    if (!("start" in object) && WIDE.includes(object.kind) && selected !== id) return null;
    const start = this.#placeOf(object);
    const from = this.#under(at, start.altitude);
    if (!from) return null;
    return this.#grip(id, (to) => {
      const now = this.#under(to, start.altitude);
      return now && { x: Math.round(start.x + now.x - from.x), y: Math.round(start.y + now.y - from.y) };
    });
  }

  #byHandle(id: string, { kind }: Handle, at: Pixel): Grip | null {
    const object = objectOf(this.#store.state(), id);
    const sight = this.#sight;
    if (!object || !sight) return null;
    const start = this.#placeOf(object);
    if (kind === "course")
      return this.#grip(id, (to) => {
        const now = this.#under(to, start.altitude);
        return now && { course: courseTo(start, now) };
      });
    if ("start" in object) {
      const rise = risePerPixel(start, sight.eye, sight.screen);
      return this.#grip(id, (to) => ({
        altitude: snapped(start.altitude + (at.y - to.y) * rise, rise, { least: 0, most: HIGHEST }),
      }));
    }
    const { top, bottom, radius } = object;
    if (kind === "size")
      return this.#grip(id, (to) => {
        const now = this.#under(to, bottom);
        const wide = now && Math.hypot(now.x - object.x, now.y - object.y);
        const step = perPixel(start, sight.eye, sight.screen);
        return wide === null ? null : { radius: snapped(wide, Math.min(step, radius), { least: 1, most: WIDEST }) };
      });
    const rise = risePerPixel({ ...start, altitude: top }, sight.eye, sight.screen);
    return this.#grip(id, (to) => ({
      top: snapped(top + (at.y - to.y) * rise, rise, { least: bottom + 1, most: HIGHEST }),
    }));
  }

  #grip(id: string, changed: (to: Pixel) => Change | null): Grip {
    let mine: Draft | null = null;
    const forget = () => {
      if (this.#draft === mine) this.#draft = null;
    };
    return {
      move: (to) => {
        const change = changed(to);
        if (!change) return;
        if (!mine) this.#store.select(id);
        this.#draft = mine = { id, change };
      },
      drop: async () => {
        if (!mine) return;
        const object = objectOf(this.#store.state(), id);
        const type = object && "start" in object ? "move_aircraft" : "change_obstacle";
        await this.#store.send({ type, id, ...mine.change });
        forget(); // лише тепер: доки програма відповідає, на екрані вже нове місце
      },
      cancel: forget,
    };
  }

  #placeOf(object: Aircraft | Obstacle): Point {
    if (!("start" in object)) return { x: object.x, y: object.y, altitude: object.bottom };
    return this.#store.state().frame?.aircraft.find(({ id }) => id === object.id) ?? object.start;
  }

  #under(at: Pixel, altitude: number): Point | null {
    const { eye, screen } = this.#sight ?? {};
    return eye && screen ? near(at, eye, screen, altitude) : null;
  }

  #carriedAt(): Point | null {
    const { carried } = this.#store.state();
    const cursor = this.#sight?.cursor;
    return carried && cursor ? this.#under(cursor, altitudeOf(carried.kind)) : null;
  }

  // --- що показати ---
  #handlesOf(now: readonly AircraftNow[], obstacles: readonly Obstacle[]): Handle[] {
    const { selected, frame, scene } = this.#store.state();
    const sight = this.#sight;
    if (!sight || !selected) return [];
    const handle = (kind: Handle["kind"], at: Point, shift: Pixel = { x: 0, y: 0 }): Handle => {
      const pixel = sight.onScreen(at);
      return { kind, at, shift, pixel: pixel && { x: pixel.x + shift.x, y: pixel.y + shift.y } };
    };
    const flying = now.find(({ id }) => id === selected);
    if (flying) {
      const route = scene?.scenario.aircraft.find(({ id }) => id === selected)?.route ?? [];
      const height = handle("height", flying, HANDLE.height);
      // На старті апарат із маршрутом дивиться на свою першу точку, крутити його нема куди
      if (route.length && frame?.state === "stopped") return [height];
      const away = HANDLE.course * perPixel(flying, sight.eye, sight.screen);
      const course = handle("course", ahead(flying, flying.course, away));
      const tight = apart(height.pixel, course.pixel) < TIGHT;
      return [tight ? handle("height", flying, HANDLE.beside) : height, course];
    }
    const thing = obstacles.find(({ id }) => id === selected);
    if (!thing) return [];
    const { x, y, top, bottom, radius } = thing;
    const edge = (side: number) => handle("size", ahead({ x, y, altitude: bottom }, sight.eye.course + side, radius));
    const right = edge(90);
    const { free } = sight.screen;
    const seen = right.pixel && right.pixel.x < free.right - NEAR_EDGE;
    return [handle("height", { x, y, altitude: top }, HANDLE.top), seen ? right : edge(-90)];
  }

  /** Число біля ручки, за яку тягнуть. */
  #told(kind: Handle["kind"]): string {
    const { altitude, top, course, radius } = this.#draft?.change ?? {};
    const metres = kind === "height" ? (altitude ?? top) : kind === "size" ? radius : undefined;
    if (metres !== undefined) return text("metres", { value: metres.toFixed(0) });
    return kind === "course" && course !== undefined ? text("degrees", { value: course.toFixed(0) }) : "";
  }

  #drawCarried(labels: Map<string, Label>): void {
    const { carried } = this.#store.state();
    const at = this.#carriedAt();
    const label = labels.get(GHOST);
    if (!carried || !at || !this.#sight) {
      this.#ring.follow([]);
      return;
    }
    const least = RING * perPixel(at, this.#sight.eye, this.#sight.screen);
    this.#ring.follow(circle(at, Math.max(isAircraft(carried.kind) ? 0 : NEW_SIZE[carried.kind].radius * 1.1, least)));
    if (label)
      labels.set(GHOST, {
        ...{ ...label, must: true, weight: 200 },
        text: { name: text(carried.pressed ? "drop_here" : "click_here"), look: "advice" },
      });
  }

  /** Доки тягнуть апарат, шлях лише приблизний: прямі від точки до точки. */
  #drawLine(now: readonly AircraftNow[]): void {
    const { scene, frame } = this.#store.state();
    const aircraft = scene?.scenario.aircraft.find(({ id }) => id === this.#draft?.id);
    const at = now.find(({ id }) => id === aircraft?.id);
    const stopped = frame?.state === "stopped";
    const route = stopped ? (aircraft?.route ?? []) : [];
    const points =
      !aircraft || !at ? [] : route.length ? [at, ...route] : [at, ahead(at, at.course, at.speed * AHEAD_S)];
    this.#line.follow(measured(points));
  }
}

interface Made<Thing> {
  readonly from: readonly Thing[];
  readonly with: unknown;
  readonly all: readonly Thing[];
}

const WIDE: readonly string[] = ["zone", "cylinder", "sphere"];

const apart = (one: Pixel | null, other: Pixel | null) =>
  one && other ? Math.hypot(one.x - other.x, one.y - other.y) : Number.POSITIVE_INFINITY;

const altitudeOf = (kind: Parameters<typeof isAircraft>[0]) => (isAircraft(kind) ? NEW_ALTITUDE[kind] : 0);

function measured(points: readonly Point[]): PathPoint[] {
  let distance = 0;
  return points.map(({ x, y, altitude }, index) => {
    const before = points[index - 1];
    if (before) distance += Math.hypot(x - before.x, y - before.y, altitude - before.altitude);
    return { x, y, altitude, distance, time: 0 };
  });
}

function circle({ x, y }: Point, radius: number): PathPoint[] {
  const points = Array.from({ length: 65 }, (_, index) => ahead({ x, y, altitude: 0 }, (index / 64) * 360, radius));
  return measured(points);
}
