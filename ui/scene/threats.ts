// Хто кому загрожує: безпечні зони, лінії між парами, місце найбільшого зближення й порада, як розійтися.

import type { Object3D } from "three";
import {
  type Aircraft,
  type AircraftNow,
  type Level,
  type Obstacle,
  SAFE,
  type Scene,
  type Suggestion,
  type Threat,
} from "../state";
import { apart, maneuverName, text } from "../texts";
import { colors } from "../theme";
import type { Point } from "./eye";
import type { Label } from "./labels";
import { edgeOf, LEVELS, lineColor, worse } from "./levels";
import { Path } from "./path";
import type { Alarm } from "./routes";
import { SafeZone } from "./safe_zone";

type Scenario = Pick<Scene["scenario"], "aircraft" | "obstacles">;

const ADVICE_S = 40; // стільки секунд шляху показуємо: далі апарат ще вирішить, коли повертатися
const ADVICE_LABEL_S = 14; // підпис стоїть там, де апарат буде через стільки секунд
const CLOSE: readonly Level[] = ["danger", "violation", "critical"]; // видно й критичну відстань

interface Zones {
  readonly well_clear: SafeZone;
  readonly nmac: SafeZone;
}

export class ThreatLayer {
  readonly #world: Object3D;
  readonly #zones = new Map<string, Zones>();
  readonly #sizes = new Map<string, string>(); // для яких розмірів їх зроблено
  readonly #pairs = new Map<string, Path>();
  readonly #advice = new Map<string, Path>();
  #aircraft: readonly Aircraft[] = [];
  #obstacles: readonly Obstacle[] = [];
  #suggestions: readonly Suggestion[] = [];

  constructor(world: Object3D) {
    this.#world = world;
  }

  replace({ aircraft, obstacles }: Scenario, suggestions: readonly Suggestion[]): void {
    if (aircraft !== this.#aircraft || obstacles !== this.#obstacles) {
      this.#aircraft = aircraft;
      this.#obstacles = obstacles;
      const there = new Set([...aircraft, ...obstacles].map(({ id }) => id));
      for (const id of [...this.#zones.keys()]) if (!there.has(id)) this.#open(id);
      for (const { id, kind } of aircraft) this.#surround(id, SAFE[kind]);
      for (const { id, radius, top, bottom } of obstacles) {
        const around = ({ radius: more, height }: { radius: number; height: number }) => ({
          radius: radius + more,
          height: (top - bottom) / 2 + height,
        });
        this.#surround(id, { well_clear: around(SAFE.obstacle.well_clear), nmac: around(SAFE.obstacle.nmac) });
      }
    }
    if (suggestions === this.#suggestions) return;
    this.#suggestions = suggestions;
    this.#clear(this.#advice);
    for (const { id, path, since, options } of suggestions) {
      if (options[0]?.maneuver.action === "keep") continue;
      const points = path.map(([x, y, altitude], second) => ({
        ...{ x, y, altitude },
        time: since + second,
        distance: 0,
      }));
      this.#advice.set(id, new Path(points, { color: colors().advice, width: 5 }, 2).addTo(this.#world));
    }
  }

  /** Повертає, до якої миті й яким кольором малювати прогноз кожного, хто в загрозі. */
  draw(
    now: number,
    aircraft: readonly AircraftNow[],
    threats: readonly Threat[],
    labels: Map<string, Label>,
  ): Map<string, Alarm> {
    const levels = new Map<string, Level>();
    const alarms = new Map<string, Alarm>();
    for (const { one, other, level, closest_in } of [...threats].reverse())
      for (const id of [one, other]) {
        levels.set(id, worse(level, levels.get(id)));
        alarms.set(id, { till: now + closest_in, color: lineColor(level) }); // перші в списку важливіші
      }
    this.#drawZones(aircraft, levels);
    this.#drawPairs(aircraft, threats);
    for (const [index, threat] of threats.entries())
      labels.set(`meeting ${threat.one} ${threat.other}`, meeting(threat, index === 0));
    this.#drawAdvice(now, labels);
    return alarms;
  }

  dispose(): void {
    this.#clear(this.#zones);
    this.#clear(this.#pairs);
    this.#clear(this.#advice);
  }

  #open(id: string): void {
    for (const zone of Object.values(this.#zones.get(id) ?? {})) zone.dispose();
    this.#zones.delete(id);
    this.#sizes.delete(id);
  }

  #surround(id: string, sizes: { well_clear: SizeOf; nmac: SizeOf }): void {
    const written = JSON.stringify(sizes);
    if (this.#sizes.get(id) === written) return;
    this.#open(id);
    this.#sizes.set(id, written);
    const zones = {
      well_clear: new SafeZone(this.#world, sizes.well_clear),
      nmac: new SafeZone(this.#world, sizes.nmac),
    };
    this.#zones.set(id, zones);
  }

  #drawZones(aircraft: readonly AircraftNow[], levels: ReadonlyMap<string, Level>): void {
    const middles = this.#obstacles.map(({ id, x, y, top, bottom }) => ({ id, x, y, altitude: (top + bottom) / 2 }));
    for (const at of [...aircraft, ...middles]) {
      const zones = this.#zones.get(at.id);
      if (!zones) continue;
      const level = levels.get(at.id) ?? "calm";
      const calm = level === "calm";
      zones.well_clear.draw(at, level);
      zones.well_clear.show(!calm || "course" in at); // перешкода й так стоїть на місці, зайвого не малюємо
      zones.nmac.draw(at, level);
      zones.nmac.show(CLOSE.includes(level));
    }
  }

  #drawPairs(aircraft: readonly AircraftNow[], threats: readonly Threat[]): void {
    const seen = new Set<string>();
    for (const { one, other, level } of threats) {
      const [from, to] = [aircraft.find(({ id }) => id === one), this.#where(other, aircraft, one)];
      if (!from || !to) continue;
      const key = `${one} ${other}`;
      seen.add(key);
      const pair = this.#pairs.get(key) ?? new Path([], edgeOf(level), 1).addTo(this.#world);
      this.#pairs.set(key, pair);
      const length = Math.hypot(from.x - to.x, from.y - to.y, from.altitude - to.altitude);
      pair.follow([
        { ...from, time: 0, distance: 0 },
        { ...to, time: 0, distance: length },
      ]);
      const { color } = edgeOf(level);
      const strong = LEVELS.indexOf(level) >= LEVELS.indexOf("violation");
      pair.look({ color, width: strong ? 3 : 1.6, ...(strong ? {} : { dash: [2, 5] }) });
    }
    for (const [key, pair] of this.#pairs)
      if (!seen.has(key)) {
        pair.dispose();
        this.#pairs.delete(key);
      }
  }

  /** Інший апарат або найближча точка перешкоди. */
  #where(id: string, aircraft: readonly AircraftNow[], own: string): Point | undefined {
    const flying = aircraft.find((one) => one.id === id);
    const obstacle = this.#obstacles.find((one) => one.id === id);
    const from = aircraft.find((one) => one.id === own);
    if (flying || !obstacle || !from) return flying;
    const away = Math.hypot(from.x - obstacle.x, from.y - obstacle.y) || 1;
    const share = Math.min(obstacle.radius / away, 1);
    return {
      x: obstacle.x + (from.x - obstacle.x) * share,
      y: obstacle.y + (from.y - obstacle.y) * share,
      altitude: Math.min(Math.max(from.altitude, obstacle.bottom), obstacle.top),
    };
  }

  #drawAdvice(now: number, labels: Map<string, Label>): void {
    for (const { id, path, since, options } of this.#suggestions) {
      const line = this.#advice.get(id);
      const [best] = options;
      if (!line || !best) continue;
      line.see({ since: now, till: since + ADVICE_S, fade: 6 });
      const at = path[Math.min(ADVICE_LABEL_S, path.length - 1)];
      if (!at) continue;
      labels.set(`advice ${id}`, {
        at: { x: at[0], y: at[1], altitude: at[2] },
        gap: 12,
        body: 0,
        weight: 40, // поступається апаратам: та сама порада є й на панелі
        must: false,
        text: {
          name: maneuverName(best.maneuver),
          number: best.closest ? text("will_pass", { apart: apart(best.closest.distance) }) : "",
          look: "advice",
        },
      });
    }
  }

  #clear(some: Map<string, Path | Zones>): void {
    for (const one of some.values())
      if (one instanceof Path) one.dispose();
      else for (const zone of [one.well_clear, one.nmac]) zone.dispose();
    some.clear();
  }
}

type SizeOf = { readonly radius: number; readonly height: number };

/** Найнебезпечніше місце підписуємо завжди, решту — коли є де. */
function meeting({ x, y, altitude, level, closest, closest_in }: Threat, worst: boolean): Label {
  return {
    at: { x, y, altitude },
    gap: 16,
    body: 10,
    weight: 70 + LEVELS.indexOf(level),
    must: worst || CLOSE.includes(level),
    spot: `meeting ${level}`,
    text: {
      name: "",
      number: text(closest_in < 1 ? "apart_now" : "apart_in", {
        apart: apart(closest.distance),
        seconds: closest_in.toFixed(0),
      }),
      look: `alarm ${level}`,
    },
  };
}
