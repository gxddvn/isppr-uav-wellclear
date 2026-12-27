import { expect, test } from "vitest";
import {
  allowed,
  axes,
  between,
  DISTANCE,
  dragged,
  type Eye,
  fitAll,
  fitBest,
  focal,
  groundUnder,
  lookingAt,
  middle,
  PITCH,
  type Point,
  type Screen,
  seesAll,
  standsAt,
  turned,
  zoomed,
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

test("карту, на яку вже дивляться, не повертаємо заради невеликого виграшу", () => {
  const [screen] = SCREENS as [Screen];
  const long = SCENE.slice(0, 2);
  const best = fitBest(long, 38, screen);
  expect(fitBest(long, 38, screen, undefined, { course: best.course + 8, worth: 0.5 }).course).toBe(best.course + 8);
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

const EYES: Eye[] = [PITCH.least, 38, PITCH.most].flatMap((pitch) =>
  [0, 130, 270].map((course) => ({ x: 300, y: -200, distance: 1500, course, pitch })),
);

test("карта їде за курсором, як би не була повернута камера", () => {
  for (const screen of SCREENS)
    for (const eye of EYES) {
      const [from, to] = [middle(screen), { x: middle(screen).x + 90, y: middle(screen).y + 40 }];
      const taken = groundUnder(from, eye, screen) as Point;
      const { x, y } = pixel(taken, dragged(eye, from, to, screen), screen);
      expect(x).toBeCloseTo(to.x, 3);
      expect(y).toBeCloseTo(to.y, 3);
    }
});

test("наближення йде до курсора, і точка під ним не зрушує навіть посеред руху", () => {
  for (const screen of SCREENS)
    for (const eye of EYES) {
      const cursor = { x: screen.free.left + 200, y: middle(screen).y + 60 };
      const under = groundUnder(cursor, eye, screen) as Point;
      const next = zoomed(eye, 0.4, screen, cursor);
      expect(next.distance).toBeCloseTo(600);
      for (const part of [0.3, 0.8, 1]) {
        const { x, y } = pixel(under, between(eye, next, part), screen);
        expect(x).toBeCloseTo(cursor.x, 3);
        expect(y).toBeCloseTo(cursor.y, 3);
      }
    }
});

test("апарат, за яким стежимо, посередині вільного місця", () => {
  for (const screen of SCREENS)
    for (const eye of EYES) {
      const drone = { x: 2000, y: 900, altitude: 120 };
      const near = lookingAt(drone, DISTANCE.least, eye);
      const { x, y } = pixel(drone, near, screen);
      expect(x).toBeCloseTo(middle(screen).x, 3);
      expect(y).toBeCloseTo(middle(screen).y, 3);
      // Камера впритул до апарата, а не між ним і землею: тоді він був би позаду
      expect(seesAll(near, [drone], screen)).toBe(true);
      const { x: east, y: north, altitude } = standsAt(near);
      expect(Math.hypot(east - drone.x, north - drone.y, altitude - drone.altitude)).toBeCloseTo(DISTANCE.least, 3);
    }
});

test("видно, коли апарат вилетів за край або сховався за панель", () => {
  const [, screen] = SCREENS as [Screen, Screen];
  const eye = fitAll(SCENE, { course: 0, pitch: 38 }, screen, { x: 40, y: 40 });
  expect(seesAll(eye, SCENE, screen, { x: 20, y: 20 })).toBe(true);
  expect(seesAll(eye, [...SCENE, { x: 9000, y: 0, altitude: 100 }], screen)).toBe(false);
  expect(seesAll(eye, [{ x: 0, y: -90_000, altitude: 100 }], screen)).toBe(false);
});

test("жодних нескінченностей, хоч би куди відвели камеру й курсор", () => {
  const extremes = [-1e6, -1, 0, 1, 1e6];
  for (const screen of SCREENS)
    for (const distance of [DISTANCE.least, DISTANCE.most])
      for (const one of EYES) {
        const eye = { ...one, distance };
        for (const x of [0, screen.width])
          for (const y of [0, screen.height]) {
            const moved = [
              dragged(eye, { x, y }, middle(screen), screen),
              dragged(eye, middle(screen), { x, y }, screen),
            ];
            const closer = [0, 1e-9, 1, 1e9].map((times) => zoomed(eye, times, screen, { x, y }));
            const around = extremes.map((by) => turned(eye, by, by));
            for (const next of [...moved, ...closer, ...around]) {
              expect(Object.values(next).every(Number.isFinite)).toBe(true);
              expect(next.pitch).toBeGreaterThanOrEqual(PITCH.least);
              expect(next.pitch).toBeLessThanOrEqual(PITCH.most);
            }
          }
      }
});
