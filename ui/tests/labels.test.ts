import { expect, test } from "vitest";
import { arrange, type Box, covered } from "../scene/labels";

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

test("підпис не заходить під панелі й не закриває напису про карту", () => {
  const room = { left: 0, top: 0, right: 400, bottom: 300 };
  const caption = { left: 250, top: 270, right: 400, bottom: 300 };
  expect(arrange([box({ x: 200, y: 280 })], room)).toEqual(["above"]);
  expect(arrange([box({ x: 390, y: 150 })], room)).toEqual(["left"]);
  expect(arrange([box({ x: 300, y: 240 })], room, [caption])).toEqual(["above"]);
});

test("важливий підпис видно й у тисняві, а решта його обходить", () => {
  const crowd = Array.from({ length: 8 }, () => box({ gap: 0, body: 30 }));
  expect(arrange([box({ must: true, body: 30, gap: 0 }), ...crowd])[0]).not.toBeNull();
  const [important, other] = arrange([box({ must: true, body: 60 }), box({ y: 5 })]);
  expect(important).not.toBeNull();
  expect(other).toBeNull();
});

test("коли вільного боку немає, важливий підпис закриває якнайменше", () => {
  const wall = (part: Partial<Box>) => box({ width: 0, height: 0, gap: 0, body: 30, ...part });
  const covered = [wall({ y: 33 }), wall({ y: -33 }), wall({ x: 70 }), wall({ x: -70 })];
  const corner = [wall({ x: 118, y: 65 }), wall({ x: -70, y: 40 }), wall({ x: 70, y: -40 }), wall({ x: -70, y: -40 })];
  const [, , , , , , , , side] = arrange([...covered, ...corner, box({ must: true })]);
  expect(side).toBe("below right");
});

test("важливий підпис не ховається за панеллю, якщо є куди відійти", () => {
  const room = { left: 0, top: 0, right: 400, bottom: 300 };
  const neighbour = box({ x: 330, y: 150, width: 0, height: 0, gap: 0, body: 12 });
  expect(arrange([neighbour, box({ x: 390, y: 150, must: true })], room)[1]).toMatch(/left/);
});

test("власний предмет підпису не заважає, навіть коли більший за відступ", () => {
  expect(arrange([box({ gap: 9, body: 7 }), box({ y: 200, gap: 9, body: 7 })])).toEqual(["below", "below"]);
});

test("значок ховається, лише коли стоїть просто на чужому предметі", () => {
  const boxes = [box({ body: 24 }), box({ x: 10, body: 10 }), box({ x: 60, body: 10 })];
  expect(boxes.map((_, index) => covered(index, boxes))).toEqual([false, true, false]);
});
