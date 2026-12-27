import { expect, test } from "vitest";
import { type Colors, type ThemeName, themes } from "../theme/colors";

const NAMES = Object.keys(themes) as ThemeName[];
const READABLE = 4.5; // WCAG 2.2, рівень AA: стільки контрасту треба звичайному тексту

function brightness(color: string): number {
  const [r = 0, g = 0, b = 0] = [1, 3, 5].map((from) => {
    const part = Number.parseInt(color.slice(from, from + 2), 16) / 255;
    return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(one: string, other: string): number {
  const [light = 0, dark = 0] = [brightness(one), brightness(other)].sort((a, b) => b - a);
  return (light + 0.05) / (dark + 0.05);
}

const PAIRS: [keyof Colors, keyof Colors][] = [
  ["text", "card"],
  ["text", "soft"],
  ["muted", "card"],
  ["main", "card"],
  ["onMain", "main"],
  ["onChosen", "chosen"],
  ["advice", "card"],
  ["onAdvice", "advice"],
  ["warning", "card"],
  ["onWarning", "warningFill"],
  ["danger", "card"],
  ["onDanger", "dangerFill"],
  ["critical", "card"],
  ["onCritical", "criticalFill"],
  ["mapText", "land"],
];

test.each(NAMES)("напис видно на своєму тлі, тема %s", (name) => {
  const colors = themes[name];
  const poor = PAIRS.filter(([ink, paper]) => contrast(colors[ink], colors[paper]) < READABLE);
  expect(poor).toEqual([]);
});

test("кольори живуть лише в ui/theme, а вигляд не ховається в розмітці", () => {
  const files = import.meta.glob<string>("../{panels,scene,state}/**/*.{ts,tsx,css}", {
    query: "?raw",
    import: "default",
    eager: true,
  });
  expect(Object.keys(files).length).toBeGreaterThan(5);
  const wrong = Object.keys(files).filter((file) => /#[0-9a-f]{6}\b|\brgba?\(|style=\{/i.test(files[file] ?? ""));
  expect(wrong).toEqual([]);
});
