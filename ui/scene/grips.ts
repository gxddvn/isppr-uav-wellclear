// Арифметика ручок: скільки метрів чи градусів означає рух миші. Без three.js, щоб перевірити тестами.

import { axes, type Eye, focal, type Pixel, type Point, type Screen, standsAt } from "./eye";

const STEPS = [1, 2, 5, 10, 20, 50, 100]; // до чого округлюємо метри, коли тягнуть мишею
const TURN = 5; // а курс — до стількох градусів
const FLATTEST = 0.35; // дивимося майже згори: висоти на екрані не видно, але тягнути її однаково можна

/** Найменший рівний крок, який помітно на екрані: здалеку тягнемо десятками метрів, зблизька — метрами. */
export function stepOf(perPixel: number): number {
  return STEPS.find((step) => step >= perPixel) ?? (STEPS.at(-1) as number);
}

export function snapped(value: number, perPixel: number, { least, most }: { least: number; most: number }): number {
  const step = stepOf(perPixel);
  return Math.min(Math.max(Math.round(value / step) * step, least), most);
}

/** Скільки метрів вгору означає одна точка екрана біля цього місця. */
export function risePerPixel(at: Point, eye: Eye, screen: Screen): number {
  return perPixel(at, eye, screen) / Math.max(axes(eye).up[2], FLATTEST);
}

/** Скільки метрів займає одна точка екрана біля цього місця. */
export function perPixel(at: Point, eye: Eye, screen: Screen): number {
  const { ahead } = axes(eye);
  const from = standsAt(eye);
  const depth = (at.x - from.x) * ahead[0] + (at.y - from.y) * ahead[1] + (at.altitude - from.altitude) * ahead[2];
  return Math.max(depth, 1) / focal(screen);
}

/** Курс від точки до точки, рівно до п'яти градусів. */
export function courseTo(from: Pick<Point, "x" | "y">, to: Pick<Point, "x" | "y">): number {
  const course = (Math.atan2(to.x - from.x, to.y - from.y) * 180) / Math.PI;
  return ((Math.round(course / TURN) * TURN) % 360) + (course < 0 && Math.round(course / TURN) !== 0 ? 360 : 0);
}

/** Точка за стільки метрів у цей бік. */
export function ahead<At extends Point>({ x, y, altitude }: At, course: number, metres: number): Point {
  const angle = (course * Math.PI) / 180;
  return { x: x + Math.sin(angle) * metres, y: y + Math.cos(angle) * metres, altitude };
}

/** Як далеко точка екрана від відрізка. */
export function awayFrom(at: Pixel, from: Pixel, to: Pixel): number {
  const [dx, dy] = [to.x - from.x, to.y - from.y];
  const share = Math.min(Math.max(((at.x - from.x) * dx + (at.y - from.y) * dy) / (dx * dx + dy * dy || 1), 0), 1);
  return Math.hypot(at.x - from.x - dx * share, at.y - from.y - dy * share);
}
