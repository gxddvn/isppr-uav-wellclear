import { expect, test } from "vitest";
import { apart, cityName, maneuverName, speak, text } from "../texts";
import en from "../texts/en.json";
import uk from "../texts/uk.json";

test("обидві мови мають ті самі слова й ті самі місця для чисел", () => {
  const places = (words: Record<string, string>) =>
    Object.entries(words).map(([key, value]) => [key, value.match(/\{\w+\}/g)?.toSorted() ?? []]);
  expect(places(en)).toEqual(places(uk));
});

test("мову міняють на ходу: слова, числа й назви міст", () => {
  const city = { name: "Київ", name_en: "Kyiv" };
  const said = () =>
    [text("start"), apart(1640), cityName(city), cityName({ name: "Село", name_en: null })]
      .join("|")
      .replace(/\s/g, " ");
  speak("uk");
  expect(said()).toBe("Старт|1,6 км|Київ|Село");
  speak("en");
  expect(said()).toBe("Start|1.6 km|Kyiv|Село");
});

test("кожен напис живе у файлах перекладу, а не в коді", () => {
  const files = import.meta.glob<string>("../{panels,scene,state,theme}/**/*.{ts,tsx}", {
    query: "?raw",
    import: "default",
    eager: true,
  });
  const words = Object.entries(files).flatMap(([file, code]) => {
    if (file.endsWith("frame_rate.ts")) return []; // це видно лише в розробці
    const own = code.replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, ""); // коментарі українські
    return [...own.matchAll(/.*[а-яіїєґ]{2}.*/gi)].map(([line]) => `${file}: ${line.trim()}`);
  });
  expect(words.filter((line) => !/console\.error|"Українська"/.test(line))).toEqual([]);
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
