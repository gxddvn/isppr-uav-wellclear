// Правки мишею: пересунути, підняти, повернути, змінити розмір і поставити нове зі списку.
//
// Доки тягнуть, міняється лише картинка. Програма дізнається все одним разом, коли відпустять: тому це одна дія, і
// «Скасувати» повертає її цілою.

import type { Object3D } from "three";
import {
  type Aircraft,
  type AircraftNow,
  changed,
  HIGHEST,
  inserted,
  isAircraft,
  NEW_ALTITUDE,
  NEW_SIZE,
  type Obstacle,
  objectOf,
  type PointChange,
  type Reply,
  type Store,
  snapped,
  stopsOf,
  type Waypoint,
  WIDEST,
} from "../state";
import { text } from "../texts";
import { colors } from "../theme";
import { ORDER } from "./backdrop";
import { type Eye, near, type Pixel, type Point, type Screen } from "./eye";
import { ahead, courseTo, perPixel, risePerPixel } from "./grips";
import type { Label } from "./labels";
import { Path, type PathPoint } from "./path";
import { drawSpots, type Spot, spotsOf } from "./points";

const GHOST = "ghost"; // те, що несуть зі списку: на сцені його ще немає
const REACH = 18; // точок екрана навколо ручки, куди ще можна влучити
const SPOT = 12; // а навколо точки маршруту — стільки
const HANDLE = {
  height: { x: 0, y: -64 },
  point: { x: 0, y: -40 },
  beside: { x: -52, y: -46 },
  top: { x: 0, y: -34 },
  course: 78,
}; // точок екрана від предмета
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

/** Те, що тягнуть, доки програма про це не знає: сам предмет або весь маршрут з однією зміненою точкою. */
interface Draft {
  readonly id: string;
  readonly point: number; // 0 — сам предмет
  readonly change: Change;
  readonly route?: readonly Waypoint[];
}

type Told = Reply | null;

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
  #spots: readonly Spot[] = [];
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
    const held = draft?.route ? null : draft; // тягнуть точку маршруту, а сам апарат стоїть
    const placed = held ? now.map((one) => (one.id === held.id ? { ...one, ...held.change } : one)) : now;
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

  /** Точки маршрутів, ручки біля вибраного, коло під тим, що несуть, і лінія за тим, що тягнуть. */
  draw(now: readonly AircraftNow[], obstacles: readonly Obstacle[], labels: Map<string, Label>): void {
    const { scene, selected, point, frame, routes } = this.#store.state();
    const path = this.#draft ? null : (routes.find(({ aircraft }) => aircraft === selected) ?? null);
    const chosen = { selected, point, path, editing: this.active, stopped: frame?.state === "stopped" };
    this.#spots = spotsOf((scene?.scenario.aircraft ?? []).map(this.#drafted), chosen);
    drawSpots(this.#spots, chosen, labels);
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
    const spot = this.#spotAt(at);
    if (spot) return this.#bySpot(spot, at);
    return under ? this.#byBody(under, at) : null;
  }

  /** Клацнули: поставити чи вибрати точку маршруту. Каже, чи клік був для маршруту. */
  click(at: Pixel): boolean {
    if (!this.active) return false;
    const spot = this.#spotAt(at);
    if (spot?.between) this.#store.addPoint(spot.at, spot.point);
    else if (spot) this.#store.select(spot.id, spot.point);
    if (spot) return true;
    const place = this.#store.state().adding ? this.#under(at, this.#lastStop()?.altitude ?? 0) : null;
    if (place) this.#store.addPoint(place);
    return place !== null;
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
    const { carried, adding } = this.#store.state();
    if (carried) return "copy";
    if (handle) return { height: "ns-resize", course: "crosshair", size: "ew-resize" }[handle.kind];
    const spot = this.active ? this.#spotAt(at) : null;
    return spot ? (spot.between ? "copy" : "move") : adding ? "crosshair" : null;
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

  /** Точка маршруту. Узялися посеред відрізка — там з'явиться нова. Старт — це сам апарат. */
  #bySpot({ id, point, between, at: start }: Spot, at: Pixel): Grip | null {
    const from = this.#under(at, start.altitude);
    const aircraft = this.#aircraftBy(id);
    if (!from || !aircraft || !point) return null;
    return this.#pointGrip(
      between ? { ...aircraft, route: inserted(aircraft, point, start) } : aircraft,
      point,
      (to) => {
        const now = this.#under(to, start.altitude);
        return now && { x: Math.round(start.x + now.x - from.x), y: Math.round(start.y + now.y - from.y) };
      },
    );
  }

  #pointGrip(aircraft: Aircraft, point: number, change: (to: Pixel) => PointChange | null): Grip {
    const { id } = aircraft;
    const before = this.#aircraftBy(id)?.route;
    let route = aircraft.route;
    return this.#hold(
      (to) => {
        const now = change(to);
        if (!now) return null;
        route = changed(aircraft, point, now);
        return { id, point, change: {}, route };
      },
      // Доки тягнули, сцену змінили клавішами, наприклад скасували правку: старий маршрут її стер би
      async () => (this.#aircraftBy(id)?.route === before ? this.#store.send({ type: "set_route", id, route }) : null),
    );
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
      const { point } = this.#store.state();
      const from = stopsOf(object)[point];
      const own = point && from ? from : start;
      const rise = risePerPixel(own, sight.eye, sight.screen);
      const higher = (to: Pixel) => ({
        altitude: snapped(own.altitude + (at.y - to.y) * rise, rise, { least: 0, most: HIGHEST }),
      });
      return point ? this.#pointGrip(object, point, higher) : this.#grip(id, higher);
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

  #grip(id: string, change: (to: Pixel) => Change | null): Grip {
    let last: Change = {};
    return this.#hold(
      (to) => {
        const now = change(to);
        if (now) last = now;
        return now && { id, point: 0, change: now };
      },
      () => {
        const type = this.#aircraftBy(id) ? "move_aircraft" : "change_obstacle";
        return this.#store.send({ type, id, ...last });
      },
    );
  }

  #hold(draft: (to: Pixel) => Draft | null, send: () => Promise<Told>): Grip {
    let mine: Draft | null = null;
    const forget = () => {
      if (this.#draft === mine) this.#draft = null;
    };
    return {
      move: (to) => {
        const now = draft(to);
        if (!now) return;
        if (!mine) this.#store.select(now.id, now.point);
        this.#draft = mine = now;
      },
      drop: async () => {
        if (!mine) return;
        await send();
        forget(); // лише тепер: доки програма відповідає, на екрані вже нове місце
      },
      cancel: forget,
    };
  }

  #aircraftBy(id: string | null): Aircraft | null {
    return this.#store.state().scene?.scenario.aircraft.find((one) => one.id === id) ?? null;
  }

  /** Апарат із маршрутом чи стартом, які зараз тягнуть. На паузі сам старт стоїть, де був. */
  readonly #drafted = (aircraft: Aircraft): Aircraft => {
    const draft = this.#draft?.id === aircraft.id ? this.#draft : null;
    if (draft?.route) return { ...aircraft, route: draft.route };
    const moved = draft && this.#store.state().frame?.state === "stopped";
    return moved ? { ...aircraft, start: { ...aircraft.start, ...draft.change } } : aircraft;
  };

  /** Звідки піде наступний відрізок маршруту, доки ставлять точки. */
  #lastStop(): Point | null {
    const aircraft = this.#aircraftBy(this.#store.state().selected);
    if (!aircraft) return null;
    return aircraft.route.at(-1) ?? this.#placeOf(aircraft);
  }

  #spotAt(at: Pixel): Spot | null {
    const near = this.#spots.map((spot) => ({ spot, away: apart(this.#sight?.onScreen(spot.at) ?? null, at) }));
    const [first] = near.filter(({ away }) => away <= SPOT).sort((one, other) => one.away - other.away);
    return first?.spot ?? null;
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
    const { selected, point, frame, scene } = this.#store.state();
    const sight = this.#sight;
    if (!sight || !selected) return [];
    const handle = (kind: Handle["kind"], at: Point, shift: Pixel = { x: 0, y: 0 }): Handle => {
      const pixel = sight.onScreen(at);
      return { kind, at, shift, pixel: pixel && { x: pixel.x + shift.x, y: pixel.y + shift.y } };
    };
    const flying = now.find(({ id }) => id === selected);
    if (flying) {
      const one = scene?.scenario.aircraft.find(({ id }) => id === selected);
      const route = one ? this.#drafted(one).route : [];
      const chosen = route[point - 1];
      if (chosen) return [handle("height", chosen, HANDLE.point)];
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
    if (this.#draft?.route) return ""; // висоту точки вже видно в її підписі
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

  /** Доки тягнуть апарат чи точку, шлях лише приблизний: прямі від точки до точки. */
  #drawLine(now: readonly AircraftNow[]): void {
    this.#line.follow(measured(this.#draft ? this.#draftLine(now) : this.#nextLeg()));
  }

  #draftLine(now: readonly AircraftNow[]): readonly Point[] {
    const { frame, routes } = this.#store.state();
    const aircraft = this.#aircraftBy(this.#draft?.id ?? null);
    const at = now.find(({ id }) => id === aircraft?.id);
    if (!aircraft || !at) return [];
    const { route } = this.#drafted(aircraft);
    if (this.#draft?.route) return frame?.state === "stopped" ? [at, ...route] : [aircraft.start, ...route];
    // На паузі частину точок уже пройдено
    const passed = routes.find((one) => one.aircraft === aircraft.id)?.passed ?? [];
    const behind = passed.filter(({ time }) => time <= (frame?.time ?? 0)).map(({ point }) => point);
    const rest = route.slice(Math.max(-1, ...behind) + 1);
    return [at, ...(rest.length ? rest : [ahead(at, at.course, at.speed * AHEAD_S)])];
  }

  /** Ставлять точки маршруту: від останньої лінія тягнеться за курсором. */
  #nextLeg(): readonly Point[] {
    const last = this.active && this.#store.state().adding ? this.#lastStop() : null;
    const cursor = this.#sight?.cursor;
    const next = last && cursor ? this.#under(cursor, last.altitude) : null;
    return last && next ? [last, next] : [];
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
