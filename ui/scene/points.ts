// Точки маршрутів: кружечки з номерами. У вибраного в редакторі видно ще й висоту, а посеред відрізків — де вставити.

import { type Aircraft, type Route, stopsOf } from "../state";
import { text } from "../texts";
import type { Point } from "./eye";
import type { Label } from "./labels";

const LEAST_LEG = 60; // на коротшому відрізку місця для вставки немає, метрів

/** Кружечок на карті, за який можна взятися мишею. */
export interface Spot {
  readonly id: string; // чий маршрут
  readonly point: number; // яка точка, а для between — якою вона стане
  readonly between: boolean; // точки ще немає, її можна тут вставити
  readonly at: Point;
}

interface Chosen {
  readonly selected: string | null;
  readonly point: number;
  readonly editing: boolean;
  readonly stopped: boolean; // апарати на старті: кружечок старту був би просто під апаратом
  readonly path: Route | null; // справжній шлях вибраного. null — його точки зараз тягнуть, шлях уже не той
}

export function spotsOf(aircraft: readonly Aircraft[], { selected, editing, stopped, path }: Chosen): Spot[] {
  return aircraft.flatMap((one) => {
    if (!one.route.length) return [];
    const { id } = one;
    const stops = stopsOf(one);
    const points = stops.map((at, point) => ({ id, point, between: false, at })).slice(stopped ? 1 : 0);
    if (!editing || id !== selected) return points;
    const between = one.route.flatMap((to, index) => {
      const from = stops[index] as Point;
      const long = Math.hypot(to.x - from.x, to.y - from.y) >= LEAST_LEG;
      const at = (path && halfwayAlong(path, index)) ?? halfway(from, to);
      return long ? [{ id, point: index + 1, between: true, at }] : [];
    });
    return [...points, ...between];
  });
}

export function drawSpots(spots: readonly Spot[], chosen: Chosen, labels: Map<string, Label>): void {
  for (const { id, point, between, at } of spots) {
    const own = chosen.editing && id === chosen.selected;
    const now = own && !between && point === chosen.point;
    const height = text("metres", { value: at.altitude.toFixed(0) });
    labels.set(`${id} ${between ? "between" : "point"} ${point}`, {
      at,
      ...{ gap: own ? 12 : 9, body: between ? 5 : 8, weight: between ? 1 : now ? 80 : own ? 60 : 3, must: now },
      spot: between ? "between" : now ? "waypoint chosen" : "waypoint",
      text: between
        ? { name: "", look: "bare" }
        : {
            name: "",
            number: own ? `${point + 1}: ${height}` : `${point + 1}`,
            look: now ? "selected" : own ? "" : "bare",
          },
    });
  }
}

const halfway = (one: Point, other: Point): Point => ({
  x: (one.x + other.x) / 2,
  y: (one.y + other.y) / 2,
  altitude: Math.round((one.altitude + other.altitude) / 2),
});

/** Середина відрізка на самій лінії: повертаючи, апарат відходить від прямої. */
function halfwayAlong({ points, passed }: Route, index: number): Point | null {
  const [begin, end] = [index ? timeOf(passed, index - 1) : points[0]?.time, timeOf(passed, index)];
  if (begin === undefined || end === undefined) return null;
  const time = (begin + end) / 2;
  const after = points.findIndex((one) => one.time >= time);
  const [from, to] = [points[after - 1], points[after]];
  if (!from || !to) return null;
  const share = (time - from.time) / (to.time - from.time || 1);
  const between = (one: number, other: number) => one + (other - one) * share;
  const altitude = Math.round(between(from.altitude, to.altitude));
  return { x: between(from.x, to.x), y: between(from.y, to.y), altitude };
}

const timeOf = (passed: Route["passed"], index: number) => passed.find(({ point }) => point === index)?.time;
