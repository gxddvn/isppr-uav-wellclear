import { Vector3 } from "three";
import { expect, test } from "vitest";
import { heading, place } from "../scene/axes";

const NORTH = new Vector3(0, 0, -1); // куди дивиться модель без повороту

test.each([
  [0, { x: 0, y: 1 }],
  [90, { x: 1, y: 0 }],
  [180, { x: 0, y: -1 }],
  [270, { x: -1, y: 0 }],
])("апарат із курсом %i дивиться туди, куди летить", (course, direction) => {
  const nose = NORTH.clone().applyAxisAngle(new Vector3(0, 1, 0), heading(course));
  expect(nose.distanceTo(place(new Vector3(), { ...direction, altitude: 0 }))).toBeLessThan(1e-9);
});
