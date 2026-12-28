import { beforeAll, expect, test, vi } from "vitest";
import { Camera, type Subject } from "../scene/camera";
import type { Point, Screen } from "../scene/eye";
import type { CameraMode } from "../state";

const SCREEN: Screen = { width: 1280, height: 720, free: { left: 0, top: 0, right: 1280, bottom: 720 } };
const LONG: Point[] = [
  { x: 0, y: 0, altitude: 100 },
  { x: 0, y: 4000, altitude: 100 },
];
const FAR = 9000; // мілісекунд після відкриття: сцену давно показано

beforeAll(() => {
  vi.stubGlobal("WheelEvent", { DOM_DELTA_LINE: 1 });
});

function opened(points: readonly Point[]) {
  const element = Object.assign(new EventTarget(), {
    setPointerCapture: () => undefined,
    getBoundingClientRect: () => ({ left: 0, top: 0 }),
  });
  const modes: CameraMode[] = [];
  const camera = new Camera(element as unknown as HTMLElement, SCREEN, {
    clicked: () => undefined,
    taken: () => null,
    dropped: () => undefined,
    changed: (mode) => modes.push(mode),
  });
  const subject = { all: points, followed: [] as readonly Point[] };
  const seen: Subject = { all: () => subject.all, followed: [] };
  let now = 0;
  /** Де камера, коли все заспокоїться. */
  const after = (passed: number) => {
    for (const until = now + passed; now < until; now += 100) camera.at(now, { ...seen, followed: subject.followed });
    return camera.at(now, { ...seen, followed: subject.followed });
  };
  const event = (type: string, part: object) =>
    element.dispatchEvent(Object.assign(new Event(type, { cancelable: true }), part));
  const wheel = (deltaY: number) =>
    event("wheel", { deltaY, deltaMode: 0, ctrlKey: false, offsetX: 640, offsetY: 360 });
  return { camera, subject, after, event, wheel, mode: () => modes.at(-1) };
}

test("порожню сцену теж видно, а коли хтось з'явиться, камера його знайде", () => {
  const { subject, after } = opened([]);
  expect(after(1000)).toMatchObject({ x: 0, y: 0 });
  subject.all = [{ x: 5000, y: 0, altitude: 100 }];
  expect(after(FAR)?.x).toBeCloseTo(5000, -1);
});

test("уся сцена лишається в кадрі, але карта посеред польоту не крутиться", () => {
  const { subject, after } = opened(LONG);
  const before = after(FAR);
  const { x, y } = { x: 2500, y: 2000 };
  subject.all = [...LONG, { x, y, altitude: 100 }, { x: -x, y, altitude: 100 }];
  const now = after(FAR);
  expect(now?.distance).toBeGreaterThan(before?.distance ?? 0);
  expect(now?.course).toBeCloseTo(before?.course ?? -1);
});

test("нову сцену видно всю, хоч її відразу й правлять", () => {
  const { camera, subject, after, mode } = opened(LONG);
  after(FAR);
  subject.all = [{ x: 5000, y: 0, altitude: 100 }];
  camera.look("whole");
  camera.stay(); // шлях і сцена приходять різними повідомленнями, а кадру між ними ще не було
  expect(after(FAR)?.x).toBeCloseTo(5000, -1);
  subject.all = [{ x: 9000, y: 0, altitude: 100 }];
  camera.stay();
  expect(after(FAR)?.x).toBeCloseTo(5000, -1);
  expect(mode()).toBe("free");
});

test("попросили показати все — карту можна повернути зручніше", () => {
  const { camera, subject, after } = opened(LONG);
  const before = after(FAR);
  subject.all = LONG.map(({ y, altitude }) => ({ x: y, y, altitude }));
  camera.look("whole");
  expect(after(FAR)?.course).not.toBeCloseTo(before?.course ?? 0, 0);
});

test("стежимо за апаратом, а коли його не стало, колесо працює далі", () => {
  const { camera, subject, after, wheel, mode } = opened(LONG);
  after(FAR);
  subject.followed = [LONG[1] as Point];
  camera.look("follow");
  const near = after(FAR);
  expect(mode()).toBe("follow");
  wheel(300);
  expect(after(FAR)?.distance).toBeGreaterThan((near?.distance ?? 0) * 1.2);
  expect(mode()).toBe("follow");

  subject.followed = [];
  const left = after(FAR);
  expect(mode()).toBe("free");
  wheel(300);
  expect(after(FAR)?.distance).toBeGreaterThan((left?.distance ?? 0) * 1.2);
});

test("людина посунула карту — далі камера стоїть, де поставили", () => {
  const { subject, after, event, mode } = opened(LONG);
  after(FAR);
  const at = (offsetX: number, offsetY: number) => ({ offsetX, offsetY, button: 0, pointerId: 1 });
  event("pointerdown", at(600, 400));
  event("pointermove", at(500, 300));
  event("pointerup", at(500, 300));
  const put = after(FAR);
  expect(mode()).toBe("free");
  subject.all = [...LONG, { x: 90_000, y: 0, altitude: 100 }];
  expect(after(FAR)).toEqual(put);
});

test("щипок у Safari наближає карту, а не сторінку", () => {
  const { after, event, mode } = opened(LONG);
  const before = after(FAR)?.distance ?? 0;
  const pinch = (type: string, scale: number) => event(type, { scale, clientX: 640, clientY: 360 });
  expect(pinch("gesturestart", 1)).toBe(false); // браузерові вже сказано не чіпати сторінку
  pinch("gesturechange", 1.5);
  pinch("gesturechange", 2);
  expect(after(FAR)?.distance).toBeCloseTo(before / 2, -1);
  expect(mode()).toBe("free");
  pinch("gesturestart", 1); // новий щипок рахує від себе, а не від попереднього
  expect(after(FAR)?.distance).toBeCloseTo(before / 2, -1);
});
