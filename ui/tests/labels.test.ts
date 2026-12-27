import { expect, test } from "vitest";
import { arrange, type Box } from "../scene/labels";

const box = (part: Partial<Box>): Box => ({
  x: 0,
  y: 0,
  width: 100,
  height: 26,
  gap: 20,
  body: 0,
  side: "below",
  ...part,
});

test("підписи, яким не тісно, лишаються на місці", () => {
  expect(arrange([box({}), box({ x: 200 }), box({ y: 150, side: "above" })])).toEqual(["below", "below", "above"]);
});

test("коли двоє зблизилися, поступається менш важливий", () => {
  expect(arrange([box({}), box({ x: 30, y: 5 })])).toEqual(["below", "above"]);
});

test("для кого місця зовсім немає, той не налазить на інших", () => {
  const crowd = Array.from({ length: 8 }, () => box({}));
  expect(arrange(crowd)).toEqual(["below", "above", "right", "left", null, null, null, null]);
});

test("підпис не закриває чужого апарата", () => {
  expect(arrange([box({ body: 15 }), box({ y: 40, body: 15 })])).toEqual(["above", "below"]);
});
