import { expect, test } from "vitest";
import { decoded, filled, insideOf, isInside, type Line, type Mesh, partsOf, ribbons } from "../scene/map/shapes";

const square = (x: number, y: number, size: number): Line =>
  new Float64Array([x, y, x + size, y, x + size, y + size, x, y + size]);

function area(meshes: Mesh[], width = 0): number {
  let sum = 0;
  for (const { positions, sides, indices } of meshes)
    for (let index = 0; index < indices.length; index += 3) {
      const corner = (offset: number) => {
        const point = (indices[index + offset] as number) * 2;
        const axis = (part: number) => (positions[point + part] ?? 0) + ((sides?.[point + part] ?? 0) * width) / 2;
        return [axis(0), axis(1)] as const;
      };
      const [a, b, c] = [corner(0), corner(1), corner(2)];
      sum += Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / 2;
    }
  return sum;
}

test("координати з файлу: перша точка, а далі зсуви", () => {
  expect([...decoded([100, 50, 10, 0, 0, -20], 0.1)]).toEqual([10, 5, 11, 5, 11, 3]);
});

test("дірка лишається діркою, а острів у ній — знову суша", () => {
  const rings = [square(40, 40, 20), square(0, 0, 100), square(20, 20, 60), square(200, 0, 10)];
  expect(partsOf(rings).map((part) => part.length)).toEqual([2, 1, 1]);
  expect(area(filled([rings]))).toBeCloseTo(100 ** 2 - 60 ** 2 + 20 ** 2 + 10 ** 2);
});

test("підпис області стоїть усередині неї, навіть коли вона гнута", () => {
  const horseshoe = new Float64Array([0, 0, 90, 0, 90, 90, 60, 90, 60, 30, 30, 30, 30, 90, 0, 90]);
  expect(isInside(...insideOf([horseshoe]), horseshoe)).toBe(true);
});

test("дорога має свою ширину й на поворотах", () => {
  const corner = new Float64Array([0, 0, 100, 0, 100, 100]);
  const [mesh] = ribbons([corner]) as [Mesh];
  expect(area([mesh], 10)).toBeCloseTo(2000);
  expect(mesh.box).toEqual([0, 0, 100, 100]);
});

test("різкий розворот не вистромлюється голкою", () => {
  const back = new Float64Array([0, 0, 100, 0, 0, 1]);
  for (const mesh of ribbons([back], { round: true }))
    for (const value of mesh.sides ?? []) expect(Math.abs(value)).toBeLessThanOrEqual(2);
});

test("однакові сусідні точки й порожні контури не ламають карти", () => {
  expect(area(ribbons([new Float64Array([5, 5, 5, 5]), new Float64Array([1, 1])]), 10)).toBe(0);
  expect(filled([[new Float64Array([0, 0, 1, 1])], []])).toEqual([]);
});

test("місто поділено на квадрати, щоб малювати лише видимі", () => {
  expect(filled([[square(0, 0, 10)], [square(20, 0, 10)], [square(5000, 0, 10)]], 1000).length).toBe(2);
});
