// Програма дає знімок 20 разів за секунду, а екран малює 60 і більше. Між знімками рухаємо апарати самі,
// тому сцена відстає від розрахунку рівно на один знімок.

import type { AircraftNow, Frame } from "../link";

export class Smooth {
  #before: Frame | null = null;
  #now: Frame | null = null;
  #arrived = 0;
  #lasts = 0; // мілісекунди до наступного знімка: на ×0,5 знімки йдуть удвічі рідше

  add(frame: Frame, at: number): void {
    // «Стоп», перемотка, пауза й крок уперед — стрибок, а не рух: між такими знімками нічого не домальовуємо
    const passed = this.#now ? frame.time - this.#now.time : 0;
    this.#before = passed > 0 && frame.state === "flying" ? this.#now : null;
    this.#lasts = (passed / frame.rate) * 1000;
    this.#now = frame;
    this.#arrived = at;
  }

  /** Яку секунду польоту зараз показує сцена. */
  time(moment: number): number {
    if (!this.#now) return 0;
    if (!this.#before) return this.#now.time;
    const part = Math.min(Math.max((moment - this.#arrived) / this.#lasts, 0), 1);
    return this.#before.time + (this.#now.time - this.#before.time) * part;
  }

  at(moment: number): readonly AircraftNow[] {
    if (!this.#now) return [];
    const { aircraft } = this.#now;
    const part = (moment - this.#arrived) / this.#lasts;
    if (!this.#before || part >= 1) return aircraft;
    const before = new Map(this.#before.aircraft.map((one) => [one.id, one]));
    return aircraft.map((after) => between(before.get(after.id) ?? after, after, Math.max(part, 0)));
  }
}

function between(from: AircraftNow, to: AircraftNow, part: number): AircraftNow {
  const mix = (a: number, b: number) => a + (b - a) * part;
  const turn = ((to.course - from.course + 540) % 360) - 180; // найкоротший бік: з 359° на 1° — це 2°, а не 358°
  return {
    ...to,
    x: mix(from.x, to.x),
    y: mix(from.y, to.y),
    altitude: mix(from.altitude, to.altitude),
    course: (from.course + turn * part + 360) % 360,
  };
}
