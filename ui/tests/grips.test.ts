import { expect, test } from "vitest";
import type { Eye, Screen } from "../scene/eye";
import { ahead, awayFrom, courseTo, perPixel, risePerPixel } from "../scene/grips";
import { snapped } from "../state";

const SCREEN: Screen = { width: 1280, height: 720, free: { left: 0, top: 0, right: 1280, bottom: 720 } };
const EYE: Eye = { x: 0, y: 0, distance: 1000, course: 0, pitch: 38 };
const ANY = { least: 0, most: 10_000 };

test("здалеку тягнемо десятками метрів, зблизька метрами, а за межі не виходимо", () => {
  expect(snapped(123.4, 0.4, ANY)).toBe(123);
  expect(snapped(123.4, 7, ANY)).toBe(120);
  expect(snapped(-30, 1, ANY)).toBe(0);
  expect(snapped(99_999, 1, ANY)).toBe(10_000);
});

test("курс рахуємо від півночі за годинниковою стрілкою, рівно до п'яти градусів", () => {
  const from = { x: 100, y: 100 };
  expect(courseTo(from, { x: 100, y: 900 })).toBe(0);
  expect(courseTo(from, { x: 900, y: 100 })).toBe(90);
  expect(courseTo(from, { x: 100, y: -900 })).toBe(180);
  expect(courseTo(from, { x: -700, y: 100 })).toBe(270);
  expect(courseTo(from, { x: 99, y: 900 })).toBe(0); // трохи лівіше півночі — однаково 0, а не 360
  expect(courseTo({ x: 0, y: 0 }, ahead({ x: 0, y: 0, altitude: 0 }, 217, 500))).toBe(215);
});

test("одна точка екрана далі означає більше метрів", () => {
  const near = perPixel({ x: 0, y: -300, altitude: 0 }, EYE, SCREEN);
  expect(perPixel({ x: 0, y: 3000, altitude: 0 }, EYE, SCREEN)).toBeGreaterThan(near * 2);
});

test("висоту можна тягнути й тоді, коли дивимося просто згори", () => {
  const down = risePerPixel({ x: 0, y: 0, altitude: 0 }, { ...EYE, pitch: 89.5 }, SCREEN);
  expect(down).toBeLessThan(perPixel({ x: 0, y: 0, altitude: 0 }, EYE, SCREEN) * 4);
});

test("у вежу влучають уздовж усієї її висоти", () => {
  const [bottom, top] = [
    { x: 100, y: 300 },
    { x: 100, y: 100 },
  ];
  expect(awayFrom({ x: 110, y: 200 }, bottom, top)).toBe(10);
  expect(awayFrom({ x: 100, y: 70 }, bottom, top)).toBe(30);
  expect(awayFrom({ x: 3, y: 4 }, { x: 0, y: 0 }, { x: 0, y: 0 })).toBe(5); // вежу видно просто згори
});
