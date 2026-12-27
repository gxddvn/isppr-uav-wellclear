// Маршрути й прогноз: пройдене — суцільно, попереду — штрихами. Шлях приходить готовим, сцена лише малює його.

import type { Object3D } from "three";
import { type Aircraft, FORECAST_S, type Kind, type Route } from "../state";
import { colors } from "../theme";
import { ORDER } from "./backdrop";
import type { Label } from "./labels";
import { Path } from "./path";

const TRAIL_S = 25; // хто летить без маршруту, того слід коротший: лінії не заплутуються
const FADE_S = 25; // а прогноз удалині тане: що далі, то він приблизніший
const DASH = [9, 7] as const;

/** Найближча небезпечна зустріч цього апарата: коли вона й якого кольору. */
export interface Alarm {
  readonly till: number;
  readonly color: string;
}

interface Shown {
  readonly route: Route;
  readonly line: Path;
  readonly shadow: Path; // на землі: видно, над чим проходить маршрут
}

export class RouteLayer {
  readonly #world: Object3D;
  readonly #ground: Object3D;
  readonly #shown = new Map<string, Shown>();
  #routes: readonly Route[] = [];
  #aircraft: readonly Aircraft[] = [];

  constructor(world: Object3D, ground: Object3D) {
    this.#world = world;
    this.#ground = ground;
  }

  replace(routes: readonly Route[], aircraft: readonly Aircraft[]): void {
    if (routes === this.#routes && aircraft === this.#aircraft) return;
    this.dispose();
    this.#routes = routes;
    this.#aircraft = aircraft;
    for (const route of routes) {
      const kind = aircraft.find(({ id }) => id === route.aircraft)?.kind;
      if (kind) this.#shown.set(route.aircraft, this.#create(route, kind));
    }
  }

  /** moving — кого зараз тягнуть мишею: його старий шлях уже неправда. */
  draw(
    now: number,
    { selected, moving }: { readonly selected: string | null; readonly moving: string | null },
    alarms: ReadonlyMap<string, Alarm>,
    labels: Map<string, Label>,
  ): void {
    for (const [id, { route, line, shadow }] of this.#shown) {
      line.object.visible = shadow.object.visible = id !== moving;
      const endless = route.ends === null;
      const seen = endless ? { since: now - TRAIL_S, till: now + FORECAST_S, fade: FADE_S } : {};
      line.see({ ...seen, now, alarm: alarms.get(id) ?? null });
      shadow.see(seen);
      if (id === selected || this.#shown.size === 1 || !endless) this.#mark(id, labels);
    }
  }

  dispose(): void {
    for (const { line, shadow } of this.#shown.values()) {
      line.dispose();
      shadow.dispose();
    }
    this.#shown.clear();
  }

  #create(route: Route, kind: Kind): Shown {
    const drone = kind !== "plane" && kind !== "helicopter";
    const line = new Path(route.points, {
      color: drone ? colors().route : colors().other,
      width: drone ? 3 : 2.2,
      dash: DASH,
    }).addTo(this.#world);
    const flat = route.points.map((point) => ({ ...point, altitude: 0 }));
    const shadow = new Path(flat, { color: colors().ground, width: 1.5, strength: 0.16 }, ORDER.shadows).addTo(
      this.#ground,
    );
    shadow.object.material.depthTest = false;
    return { route, line, shadow };
  }

  /** Точки маршруту з номерами. Старт — перша. */
  #mark(id: string, labels: Map<string, Label>): void {
    const aircraft = this.#aircraft.find((one) => one.id === id);
    if (!aircraft?.route.length) return;
    for (const [index, at] of [aircraft.start, ...aircraft.route].entries())
      labels.set(`${id} point ${index}`, {
        at,
        gap: 9,
        body: 7,
        weight: 3,
        must: false,
        spot: "waypoint",
        text: { name: "", number: `${index + 1}`, look: "bare" },
      });
  }
}
