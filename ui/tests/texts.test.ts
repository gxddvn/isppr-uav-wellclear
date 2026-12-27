import { expect, test } from "vitest";
import en from "../texts/en.json";
import uk from "../texts/uk.json";

const places = (text: string) => (text.match(/\{\w+\}/g) ?? []).sort();

test("обидві мови мають ті самі тексти й ті самі місця для чисел", () => {
  expect(Object.keys(en)).toEqual(Object.keys(uk));
  for (const key of Object.keys(uk) as (keyof typeof uk)[]) {
    expect(en[key]).not.toBe("");
    expect(places(en[key])).toEqual(places(uk[key]));
  }
});
