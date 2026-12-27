// Арифметика профілю висоти: яку частину польоту показати, де які підписи й лінії. Без React, щоб перевірити тестами.

import { FORECAST_S, type Route } from "../../state";

const BEHIND_S = 45; // хто летить без кінця, у того видно стільки секунд позаду
const TICKS = 4; // стільки ліній висоти, не більше
const STEPS = [10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000];
const HEADROOM = 1.12; // над найвищою точкою лишаємо місце підпису

export interface Span {
  readonly from: number;
  readonly to: number;
}

/**
 * Відрізок часу на профілі, секунди польоту. Маршрут видно цілий, і те, що після нього, теж. Політ без кінця пливе
 * разом із часом.
 */
export function spanOf({ points, ends }: Route, now: number): Span {
  const start = points[0]?.time ?? 0;
  if (ends !== null) return { from: start, to: Math.max(ends, now, start + 1) };
  const from = Math.max(now - BEHIND_S, start);
  return { from, to: from + BEHIND_S + FORECAST_S };
}

/** Висоти, біля яких проводимо лінії: від нуля до найвищої. */
export function heightsUpTo(highest: number): number[] {
  const step = STEPS.find((one) => (highest * HEADROOM) / one <= TICKS) ?? highest;
  return Array.from({ length: Math.ceil((highest * HEADROOM) / step) + 1 }, (_, index) => index * step);
}

interface Moment {
  readonly time: number;
  readonly altitude: number;
}

/** Висота в цю мить: між точками шлях прямий. */
export function altitudeAt(points: readonly Moment[], time: number): number {
  const after = points.findIndex((one) => one.time >= time);
  const [from, to] = [points[after - 1], points[after]];
  if (!to) return points.at(-1)?.altitude ?? 0;
  if (!from) return to.altitude;
  return from.altitude + ((to.altitude - from.altitude) * (time - from.time)) / (to.time - from.time || 1);
}

/** Шматок лінії між двома митями, з точними кінцями. */
export function cut<Point extends Moment>(points: readonly Point[], { from, to }: Span): Moment[] {
  if (!points.length || to <= from) return [];
  const inside = points.filter(({ time }) => time > from && time < to);
  return [
    { time: from, altitude: altitudeAt(points, from) },
    ...inside,
    { time: to, altitude: altitudeAt(points, to) },
  ];
}

/** Сходинки мінімальної висоти: кожна триває до наступної. */
export function steps(floor: readonly Moment[], span: Span): Moment[] {
  const seen = floor.flatMap((one, index) => {
    const until = floor[index + 1]?.time ?? Number.POSITIVE_INFINITY;
    const [from, to] = [Math.max(one.time, span.from), Math.min(until, span.to)];
    return from < to
      ? [
          { ...one, time: from },
          { ...one, time: to },
        ]
      : [];
  });
  return seen;
}

interface Written {
  readonly x: number;
  readonly width: number;
}

/** Які підписи в рядку помістяться: перші в списку важливіші. */
export function fitting<Label extends Written>(labels: readonly Label[], spare = 8): Label[] {
  const placed: Label[] = [];
  for (const label of labels)
    if (placed.every((one) => Math.abs(one.x - label.x) >= (one.width + label.width) / 2 + spare)) placed.push(label);
  return placed;
}

const EVERY_S = 15; // політ без кінця: підписуємо кожні стільки секунд

/** Які миті підписати внизу: точки маршруту, а в польоті без кінця — рівні проміжки. */
export function marksOf({ passed, ends }: Route, { from, to }: Span): number[] {
  if (ends !== null) return [from, to, ...passed.map(({ time }) => time)];
  const first = Math.ceil(from / EVERY_S) * EVERY_S;
  return Array.from({ length: Math.floor((to - first) / EVERY_S) + 1 }, (_, index) => first + index * EVERY_S);
}
