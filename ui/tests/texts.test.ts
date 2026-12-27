import { expect, test } from "vitest";
import { apart, maneuverName } from "../texts";
import en from "../texts/en.json";
import uk from "../texts/uk.json";

test("обидві мови мають ті самі слова й ті самі місця для чисел", () => {
  const places = (words: Record<string, string>) =>
    Object.entries(words).map(([key, value]) => [key, value.match(/\{\w+\}/g)?.toSorted() ?? []]);
  expect(places(en)).toEqual(places(uk));
});

test("відстань здалеку в кілометрах", () => {
  expect(apart(62.7)).toMatch(/^63\s/);
  expect(apart(1640)).toMatch(/^1[.,]6\s/);
});

test("у назві маневру є його розмір, якщо він є", () => {
  expect(maneuverName({ action: "right", amount: 30 })).toMatch(/30°$/);
  expect(maneuverName({ action: "climb", amount: 20 })).toMatch(/20\s/);
  expect(maneuverName({ action: "hover", amount: 0 })).not.toMatch(/\d/);
  expect(maneuverName({ action: "left", amount: 90, speed: 21 })).toMatch(/90°, .*21\s/);
});
