import { expect, test } from "vitest";
import { read } from "../scene/map/city";
import { lighter, MIDDLE, STEP } from "../site/lighter";

const square = (x: number, y: number, size: number) => [x, y, size, 0, 0, size, -size, 0].map((one) => one * 10);
const about = { step: 0.1, border: [square(-20_000, -20_000, 40_000)], districts: [] };
const rows = (layers: Record<string, object[]>) =>
  [about, ...Object.entries(layers).map(([layer, items]) => ({ layer, items }))].map((one) => JSON.stringify(one));
const kept = (layer: string, items: object[]) => JSON.parse(lighter(rows({ [layer]: items }))[1] as string).items;

test("поблизу польотів лишається все, далі зникає лише дрібне", () => {
  const road = (kind: string, x: number) => ({ kind, lines: [[x * 10, MIDDLE.y * 10, 1000, 0]] });
  const roads = [road("footway", 0), road("footway", 15_000), road("primary", 15_000)];
  expect(kept("roads", roads).map(({ kind }: { kind: string }) => kind)).toEqual(["footway", "primary"]);
  expect(kept("buildings", [{ contours: [square(0, 0, 20)] }, { contours: [square(18_000, 0, 20)] }])).toHaveLength(1);
  expect(kept("water", [{ contours: [square(18_000, 0, 20)] }])).toHaveLength(1);
});

test("лінія лишається на місці: похибка не росте вздовж неї", () => {
  const long = [0, 0, ...Array.from({ length: 2000 }, () => [13, 7]).flat()];
  const [line] = kept("roads", [{ kind: "primary", lines: [long] }])[0].lines as number[][];
  const end = [0, 1].map(
    (side) => (line ?? []).filter((_, index) => index % 2 === side).reduce((sum, one) => sum + one, 0) * STEP,
  );
  expect(end).toEqual([2600, 1400]);
});

test("полегшену карту читає той самий код, що й повну", () => {
  const map = read(lighter(rows({ water: [{ name: "Дніпро", contours: [square(0, 0, 300)] }], roads: [] })));
  expect(map.areas.water?.[0]?.box).toEqual([0, 0, 300, 300]);
});
