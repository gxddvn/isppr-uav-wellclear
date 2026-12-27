import { expect, test } from "vitest";
import type { AircraftNow, Frame } from "../link/contract";
import { flight } from "../link/samples";
import { Smooth } from "../state/smooth";

function frame(time: number, part: Partial<AircraftNow>): Frame {
  const aircraft = {
    id: "a",
    x: 0,
    y: 0,
    altitude: 50,
    min_altitude: 30,
    course: 0,
    speed: 10,
    level: "calm" as const,
    ...part,
  };
  return { type: "frame", state: "flying", rate: 1, since: 0, till: time, time, aircraft: [aircraft] };
}

test("між знімками апарат рухається рівно", () => {
  const smooth = new Smooth();
  smooth.add(frame(0, { x: 0 }), 1000);
  smooth.add(frame(0.05, { x: 10 }), 1050);
  expect(smooth.at(1050)[0]?.x).toBe(0);
  expect(smooth.at(1075)[0]?.x).toBe(5);
  expect(smooth.at(1100)[0]?.x).toBe(10);
  expect(smooth.at(5000)[0]?.x).toBe(10); // знімків немає — далі останнього не вгадуємо
});

test("на ×0,5 знімки йдуть удвічі рідше, а рух так само рівний", () => {
  const smooth = new Smooth();
  smooth.add({ ...frame(0, { x: 0 }), rate: 0.5 }, 0);
  smooth.add({ ...frame(0.05, { x: 10 }), rate: 0.5 }, 100);
  expect(smooth.at(150)[0]?.x).toBe(5);
  expect(smooth.at(200)[0]?.x).toBe(10);
});

test("на паузі показуємо саме ту мить, у якій стоїмо", () => {
  const smooth = new Smooth();
  smooth.add(frame(3, { x: 0 }), 0);
  smooth.add({ ...frame(4, { x: 100 }), state: "paused" }, 50); // крок на секунду вперед
  expect(smooth.at(51)[0]?.x).toBe(100);
});

test("через північ курс іде найкоротшим боком", () => {
  const smooth = new Smooth();
  smooth.add(frame(0, { course: 359 }), 0);
  smooth.add(frame(0.05, { course: 3 }), 50);
  expect(smooth.at(75)[0]?.course).toBeCloseTo(1);
});

test("«Стоп» повертає одразу, а не везе через усю сцену", () => {
  const smooth = new Smooth();
  smooth.add(frame(8, { x: 500 }), 0);
  smooth.add(frame(0, { x: 0 }), 50);
  expect(smooth.at(60)[0]?.x).toBe(0);
});

test("у записаному польоті немає ривків", () => {
  const smooth = new Smooth();
  let last: AircraftNow | undefined;
  let longest = 0;
  for (const [index, one] of flight.entries()) {
    smooth.add(one, index * 50);
    for (let moment = index * 50; moment < (index + 1) * 50; moment += 10) {
      const now = smooth.at(moment)[0];
      if (last && now) longest = Math.max(longest, Math.hypot(now.x - last.x, now.y - last.y));
      last = now;
    }
  }
  expect(longest).toBeGreaterThan(0.1);
  expect(longest).toBeLessThan(0.16); // 15 м/с × 10 мс = 0,15 м
});
