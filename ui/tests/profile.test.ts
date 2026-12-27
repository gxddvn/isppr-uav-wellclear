import { expect, test } from "vitest";
import { altitudeAt, cut, fitting, heightsUpTo, marksOf, spanOf, steps } from "../panels/profile/scale";
import type { Route } from "../state";

const points = [
  { time: 0, distance: 0, x: 0, y: 0, altitude: 60 },
  { time: 10, distance: 150, x: 0, y: 150, altitude: 60 },
  { time: 30, distance: 450, x: 0, y: 450, altitude: 120 },
];
const route = (part: Partial<Route>): Route => ({
  aircraft: "a1",
  points,
  floor: [],
  passed: [{ point: 0, time: 10 }],
  nearby: [],
  ends: 30,
  length: 450,
  ...part,
});

test("маршрут видно від старту до кінця, хоч яка зараз секунда", () => {
  expect(spanOf(route({}), 0)).toEqual({ from: 0, to: 30 });
  expect(spanOf(route({}), 29)).toEqual({ from: 0, to: 30 });
});

test("апарат долетів до кінця маршруту й летить далі: нинішню мить усе одно видно", () => {
  expect(spanOf(route({}), 42)).toEqual({ from: 0, to: 42 });
});

test("політ без кінця пливе разом із часом, і весь прогноз видно", () => {
  const endless = route({ ends: null });
  expect(spanOf(endless, 10)).toEqual({ from: 0, to: 135 });
  expect(spanOf(endless, 100)).toEqual({ from: 55, to: 190 });
});

test("висота між точками шляху", () => {
  expect(altitudeAt(points, 5)).toBe(60);
  expect(altitudeAt(points, 20)).toBe(90);
  expect(altitudeAt(points, 99)).toBe(120);
  expect(altitudeAt([], 5)).toBe(0);
});

test("відрізок шляху має точні кінці", () => {
  expect(cut(points, { from: 5, to: 20 }).map(({ time, altitude }) => [time, altitude])).toEqual([
    [5, 60],
    [10, 60],
    [20, 90],
  ]);
  expect(cut(points, { from: 20, to: 20 })).toEqual([]);
});

test("мінімальна висота йде сходинками", () => {
  const floor = [
    { time: 0, altitude: 30 },
    { time: 12, altitude: 80 },
  ];
  expect(steps(floor, { from: 5, to: 20 })).toEqual([
    { time: 5, altitude: 30 },
    { time: 12, altitude: 30 },
    { time: 12, altitude: 80 },
    { time: 20, altitude: 80 },
  ]);
});

test("ліній висоти небагато, і найвища точка під ними", () => {
  for (const highest of [30, 64, 100, 170, 300, 4000]) {
    const heights = heightsUpTo(highest);
    expect(heights.length).toBeLessThanOrEqual(6);
    expect(heights.at(-1)).toBeGreaterThan(highest);
  }
});

test("підписи часу не налазять, перший — найважливіший", () => {
  const labels = [50, 60, 120].map((x) => ({ x, width: 30 }));
  expect(fitting(labels).map(({ x }) => x)).toEqual([50, 120]);
  expect(marksOf(route({}), { from: 0, to: 30 })).toEqual([0, 30, 10]);
  expect(marksOf(route({ ends: null }), { from: 20, to: 70 })).toEqual([30, 45, 60]);
});
