import { expect, test } from "vitest";
import { read } from "../scene/map/city";
import { around, placed, readable, type Spot } from "../scene/map/names";

const box = (x: number, y: number, size: number) => [x, y, size, 0, 0, size, -size, 0];
const about = {
  step: 0.1,
  border: [box(0, 0, 100_000)],
  districts: [
    { id: "relation/1", name: "Поділ", name_en: "Podil", contours: [box(0, 0, 100_000), box(20_000, 20_000, 60_000)] },
  ],
};
const layers = [
  {
    layer: "roads",
    items: [
      { kind: "primary", name: "Набережна", lines: [[0, 0, 50_000, 0]] },
      { kind: "footway", lines: [[0, 0, 100, 0]] },
      {
        kind: "residential",
        name: "Довга",
        lines: [
          [0, 0, 5000, 0],
          [6000, 0, 4000, 0],
          [90_000, 0, 4000, 0],
        ],
      },
    ],
  },
  { layer: "railways", items: [{ kind: "rail", lines: [[0, 0, 100, 0]] }] },
  { layer: "rivers", items: [{ kind: "river", lines: [[0, 0, 100, 0]] }] },
  { layer: "water", items: [{ name: "Озеро", contours: [box(0, 0, 1000)] }] },
  { layer: "parks", items: [{ name: "116", contours: [box(0, 0, 1000)] }, { contours: [box(0, 0, 1000)] }] },
  { layer: "buildings", items: [{ contours: [box(0, 0, 100)] }, { contours: [box(90_000, 0, 100)] }] },
];
const map = read([about, ...layers].map((row) => JSON.stringify(row)));

test("кожна лінія йде у свій різновид, а різновид можна вимкнути здалеку", () => {
  const drawn = Object.entries(map.lines).filter(([, meshes]) => meshes.length);
  expect(drawn.map(([kind]) => kind)).toEqual(["rivers", "paths", "streets", "major", "rail"]);
});

test("назва району стоїть у самому районі, а не в його дірці", () => {
  const [district] = map.districts;
  expect(district?.english).toBe("Podil");
  const [x, y] = [district?.x ?? 0, district?.y ?? 0];
  expect(x > 0 && x < 10_000 && y > 0 && y < 10_000).toBe(true);
  expect(x > 2000 && x < 8000 && y > 2000 && y < 8000).toBe(false);
});

test("номерів лісових кварталів і сусідніх шматків тієї самої вулиці на карті не пишемо", () => {
  expect(map.names.map(({ text }) => text)).toEqual(["Поділ", "Набережна", "Довга", "Довга", "Озеро"]);
});

test("будинки поділено на квадрати", () => {
  expect(map.areas.buildings.length).toBe(2);
});

const spot = (x: number, y: number, angle = 0): Spot => ({ x, y, width: 100, height: 10, angle });

test("написи не накладаються, важливіший лишається", () => {
  const [first, near, far] = [spot(0, 0), spot(60, 5), spot(300, 0)];
  expect(placed([first, near, far], 10)).toEqual([first, far]);
  expect(placed([first, far], 1)).toEqual([first]);
});

test("межі похилого напису", () => {
  const [left, top, right, bottom] = around(spot(0, 0, Math.PI / 2)).map(Math.round);
  expect([left, top, right, bottom]).toEqual([-5, -50, 5, 50]);
});

test("напис уздовж вулиці ніколи не догори дриґом", () => {
  for (let angle = -7; angle < 7; angle += 0.1) expect(Math.cos(readable(angle))).toBeGreaterThanOrEqual(-1e-9);
});
