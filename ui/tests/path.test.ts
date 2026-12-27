import { expect, test } from "vitest";
import { Path } from "../scene/path";

const points = [0, 1, 2].map((time) => ({ x: time * 10, y: 0, altitude: 50, time, distance: time * 10 }));

test("лінії нічого не ділять у відеокарті: одну прибрали, решта лишилася", () => {
  const [one, other] = [
    new Path(points, { color: "#ffffff", width: 2 }),
    new Path(points, { color: "#ffffff", width: 2 }),
  ];
  const parts = ({ object: { geometry } }: Path) => [geometry.index, ...Object.values(geometry.attributes)];
  expect(parts(one)).toHaveLength(5);
  expect(parts(one).filter((part) => parts(other).includes(part))).toEqual([]);
});

test("інша кількість точок — інша лінія, та сама — той самий буфер", () => {
  const path = new Path(points, { color: "#ffffff", width: 2 });
  const { geometry } = path.object;
  path.follow(points.map((point) => ({ ...point, y: 5 })));
  expect(path.object.geometry).toBe(geometry);
  path.follow(points.slice(1));
  expect(path.object.geometry.instanceCount).toBe(1);
});
