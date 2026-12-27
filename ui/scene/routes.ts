// Маршрути й прогноз: пройдене — суцільно, попереду — штрихами. Шлях приходить готовим, сцена лише малює його.

import type { Object3D } from "three";
import { type Aircraft, FORECAST_S, type Route } from "../state";
import { colors } from "../theme";
import { ORDER } from "./backdrop";
import { Path, type PathPoint } from "./path";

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
  readonly stems: readonly Path[]; // від точок маршруту до землі: видно, як вони високо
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
      const one = aircraft.find(({ id }) => id === route.aircraft);
      if (one) this.#shown.set(route.aircraft, this.#create(route, one));
    }
  }

  /** moving — кого зараз тягнуть мишею: його старий шлях уже неправда. */
  draw(now: number, moving: string | null, alarms: ReadonlyMap<string, Alarm>): void {
    for (const [id, { route, line, shadow, stems }] of this.#shown) {
      for (const path of [line, shadow, ...stems]) path.object.visible = id !== moving;
      const endless = route.ends === null;
      const seen = endless ? { since: now - TRAIL_S, till: now + FORECAST_S, fade: FADE_S } : {};
      line.see({ ...seen, now, alarm: alarms.get(id) ?? null });
      shadow.see(seen);
    }
  }

  dispose(): void {
    for (const { line, shadow, stems } of this.#shown.values())
      for (const path of [line, shadow, ...stems]) path.dispose();
    this.#shown.clear();
  }

  #create(route: Route, { kind, route: stops }: Aircraft): Shown {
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
    const stems = stops.map(({ x, y, altitude }) => {
      const [top, bottom] = [altitude, 0].map((at) => ({ x, y, altitude: at, distance: altitude - at, time: 0 }));
      return new Path([top, bottom] as PathPoint[], {
        color: colors().ground,
        width: 1.5,
        dash: [4, 4],
        strength: 0.5,
      });
    });
    for (const stem of stems) stem.addTo(this.#world);
    return { route, line, shadow, stems };
  }
}
