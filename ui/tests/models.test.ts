import { Box3, Mesh, type Object3D, Vector3 } from "three";
import { expect, test } from "vitest";
import { aircraftModel, obstacleModel, SIZE } from "../scene/models";
import type { Kind, Obstacle } from "../state";

const KINDS = Object.keys(SIZE) as Kind[];
const MOST_TRIANGLES = 30_000; // стільки мала одна модель у старій програмі
const MOST_PARTS = 7; // кожна частина — окремий виклик до відеокарти

const box = (model: Object3D) => new Box3().setFromObject(model, true);
const parts = (model: Object3D) => model.children.filter((part): part is Mesh => part instanceof Mesh);
const triangles = (model: Object3D) =>
  parts(model).reduce((sum, { geometry }) => sum + (geometry.getAttribute("position")?.count ?? 0) / 3, 0);

test.each(KINDS)("апарат справжнього розміру й дивиться на північ: %s", (kind) => {
  const model = aircraftModel(kind);
  const { x, y, z } = box(model).getSize(new Vector3());
  expect(Math.max(x, z)).toBeGreaterThan(SIZE[kind] * 0.85);
  expect(Math.max(x, z)).toBeLessThan(SIZE[kind] * 1.15);
  expect(y).toBeLessThan(Math.max(x, z)); // не стоїть на хвості
  const middle = box(model).getCenter(new Vector3());
  expect(Math.abs(middle.x)).toBeLessThan(SIZE[kind] * 0.03); // лівий бік такий самий, як правий
});

test("дуже тонка вежа не перетворюється на мільйон балок", () => {
  const model = obstacleModel({ kind: "tower", top: 500, bottom: 0, radius: 0.01 } as Obstacle);
  if (model) expect(triangles(model)).toBeLessThan(MOST_TRIANGLES);
});

test("літак і гелікоптер мають хвіст позаду", () => {
  for (const kind of ["plane", "helicopter"] as const) {
    const { min, max } = box(aircraftModel(kind));
    expect(max.z).toBeGreaterThan(-min.z); // північ у three.js — це −z
  }
});

const SOLID: Obstacle[] = (
  [
    ["tower", 100, 5],
    ["tower", 300, 20],
    ["mast", 60, 2],
    ["mast", 12, 0.5],
    ["crane", 90, 40],
    ["crane", 25, 10],
  ] as const
).map(([kind, top, radius]) => ({ id: "o1", kind, number: 1, x: 0, y: 0, top, bottom: 0, radius }) as Obstacle);

test.each(SOLID)("перешкода не більша, ніж про неї знає програма: $kind $top м", (obstacle) => {
  const model = obstacleModel(obstacle);
  if (!model) throw new Error("немає моделі");
  const { min, max } = box(model);
  expect(min.y).toBeGreaterThan(-obstacle.radius * 0.05); // кінці балок навскоси
  expect(max.y).toBeCloseTo(obstacle.top, 0);
  expect(Math.max(max.x, -min.x, max.z, -min.z)).toBeLessThan(obstacle.radius * 1.1);
});

test("моделі легкі для відеокарти", () => {
  for (const model of [...KINDS.map(aircraftModel), ...SOLID.map(obstacleModel)]) {
    if (!model) throw new Error("немає моделі");
    expect(triangles(model)).toBeLessThan(MOST_TRIANGLES);
    expect(parts(model).length).toBeLessThanOrEqual(MOST_PARTS);
  }
});
