import { expect, test } from "vitest";
import { edgeOf, fillOf, LEVELS, worse } from "../scene/levels";

test("рівні різняться не лише кольором, а й лінією", () => {
  const drawn = LEVELS.map((level) => {
    const { width, dash } = edgeOf(level);
    return `${width} ${dash}`;
  });
  expect(new Set(drawn).size).toBe(LEVELS.length);
});

test("що небезпечніше, то помітніше", () => {
  const widths = LEVELS.map((level) => edgeOf(level).width);
  expect(widths).toEqual(widths.toSorted((one, other) => one - other));
  expect(fillOf("critical").opacity).toBeGreaterThan(fillOf("danger").opacity);
});

test("з двох загроз показуємо гіршу", () => {
  expect(worse("warning", "danger")).toBe("danger");
  expect(worse("violation", "danger")).toBe("violation");
  expect(worse("warning", undefined)).toBe("warning");
});
