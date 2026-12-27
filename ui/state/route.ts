// Правки маршруту: зі старого маршруту — новий. Точка 0 — сам апарат на старті, далі точки маршруту від першої.

import type { Aircraft, Command, Waypoint } from "../link";

export type Stop = Pick<Waypoint, "x" | "y" | "altitude">;
export type PointChange = Partial<Waypoint>;

/** Старт і всі точки за ним. */
export function stopsOf({ start, route }: Aircraft): readonly Stop[] {
  return [start, ...route];
}

export function changed({ route }: Aircraft, point: number, change: PointChange): readonly Waypoint[] {
  return route.map((one, index) => (index === point - 1 ? { ...one, ...change } : one));
}

/** Нова точка стає під цим номером, наступні зсуваються. */
export function inserted({ route }: Aircraft, point: number, { x, y, altitude }: Stop): readonly Waypoint[] {
  return [...route.slice(0, point - 1), { x, y, altitude, speed: null }, ...route.slice(point - 1)];
}

export function without({ route }: Aircraft, point: number): readonly Waypoint[] {
  return route.filter((_, index) => index !== point - 1);
}

/** Команда, яка міняє точку. Старт пересувають разом з апаратом, решту — новим маршрутом. */
export function changing(aircraft: Aircraft, point: number, { speed, ...place }: PointChange): Command {
  const { id } = aircraft;
  if (!point) return { type: "move_aircraft", id, ...place };
  const change = speed === undefined ? place : { ...place, speed };
  return { type: "set_route", id, route: changed(aircraft, point, change) };
}
