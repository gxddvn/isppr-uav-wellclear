import { expect, test } from "vitest";
import {
  allowed,
  axes,
  between,
  type Eye,
  fitAll,
  fitBest,
  focal,
  groundUnder,
  middle,
  PITCH,
  type Point,
  type Screen,
  standsAt,
} from "../scene/eye";

const SCREENS: Screen[] = [
  { width: 1280, height: 800, free: { left: 0, top: 0, right: 1280, bottom: 800 } },
  { width: 1024, height: 740, free: { left: 0, top: 76, right: 700, bottom: 500 } },
  { width: 1280, height: 720, free: { left: 0, top: 76, right: 920, bottom: 480 } },
];
const SCENE: Point[] = [
  { x: 0, y: 0, altitude: 110 },
  { x: 60, y: 5600, altitude: 130 },
  { x: 900, y: 1200, altitude: 0 },
];

function pixel(point: Point, eye: Eye, screen: Screen) {
  const { ahead, right, up } = axes(eye);
  const from = standsAt(eye);
  const to = [point.x - from.x, point.y - from.y, point.altitude - from.altitude] as const;
  const along = (axis: readonly number[]) => to.reduce((sum, value, index) => sum + value * (axis[index] ?? 0), 0);
  const center = middle(screen);
  return {
    x: center.x + (along(right) / along(ahead)) * focal(screen),
    y: center.y - (along(up) / along(ahead)) * focal(screen),
    depth: along(ahead),
  };
}

test.each(SCREENS)("усе видно й ніщо не сховалося за панеллю, вікно $width × $height", (screen) => {
  for (const pitch of [PITCH.least, 38, 70, PITCH.most])
    for (const course of [0, 45, 200]) {
      const eye = fitAll(SCENE, { course, pitch }, screen, { x: 40, y: 40 });
      const seen = SCENE.map((point) => pixel(point, eye, screen));
      for (const { x, y, depth } of seen) {
        expect(depth).toBeGreaterThan(0);
        expect(x).toBeGreaterThanOrEqual(screen.free.left + 39);
        expect(x).toBeLessThanOrEqual(screen.free.right - 39);
        expect(y).toBeGreaterThanOrEqual(screen.free.top + 39);
        expect(y).toBeLessThanOrEqual(screen.free.bottom - 39);
      }
    }
});

test("витягнуту сцену кладемо вздовж екрана, а рівну показуємо північчю вгору", () => {
  const [screen] = SCREENS as [Screen];
  const long = SCENE.slice(0, 2); // двоє летять назустріч із півночі на південь
  const north = fitAll(long, { course: 0, pitch: 38 }, screen);
  expect(fitBest(long, 38, screen).distance).toBeLessThan(north.distance * 0.85);
  const square = [0, 1, 2, 3].map((one) => ({ x: (one % 2) * 300, y: one > 1 ? 300 : 0, altitude: 60 }));
  expect(fitBest(square, 38, screen).course).toBe(0);
});

test("один апарат теж видно, і не впритул", () => {
  for (const screen of SCREENS) {
    const eye = fitAll([{ x: 10, y: 20, altitude: 100 }], { course: 30, pitch: 38 }, screen);
    expect(pixel({ x: 10, y: 20, altitude: 100 }, eye, screen).x).toBeCloseTo(middle(screen).x);
    expect(standsAt(eye).altitude).toBeGreaterThan(100);
  }
});

test("точка землі під курсором — та сама, що намальована під ним", () => {
  const eye = allowed({ x: 500, y: -200, distance: 1500, course: 130, pitch: 40 });
  for (const screen of SCREENS) {
    const point = groundUnder({ x: 300, y: 600 }, eye, screen);
    if (!point) throw new Error("там земля");
    const back = pixel(point, eye, screen);
    expect(back.x).toBeCloseTo(300);
    expect(back.y).toBeCloseTo(600);
  }
});

test("на крайніх кутах немає ділення на нуль, а в небі немає землі", () => {
  const [screen] = SCREENS as [Screen];
  for (const pitch of [-90, 0, PITCH.least, 90, 180])
    for (const distance of [0, 60, 1e9]) {
      const eye = allowed({ x: 0, y: 0, distance, course: -725, pitch });
      expect(standsAt(eye).altitude).toBeGreaterThan(0);
      for (const y of [0, 400, 800]) {
        const point = groundUnder({ x: 640, y }, eye, screen);
        if (point) expect(Number.isFinite(point.x) && Number.isFinite(point.y)).toBe(true);
      }
    }
  const flat = allowed({ x: 0, y: 0, distance: 1000, course: 0, pitch: PITCH.least });
  expect(groundUnder({ x: 640, y: 0 }, flat, screen)).toBeNull();
});

test("камера повертається найкоротшим боком", () => {
  const eye = { x: 0, y: 0, distance: 100, course: 350, pitch: 40 };
  expect(between(eye, { ...eye, course: 10 }, 0.5).course).toBeCloseTo(0);
});
