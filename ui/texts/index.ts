// Усі слова програми. Мову поки бере від системи, перемикач додасть UW-UI-006.

import en from "./en.json";
import uk from "./uk.json";

export type TextKey = keyof typeof uk;

const languages: Record<"uk" | "en", Record<TextKey, string>> = { uk, en };
export const language = navigator.language.startsWith("uk") ? "uk" : "en";
const number = new Intl.NumberFormat(language, { maximumFractionDigits: 1, minimumFractionDigits: 1 });

export function text(key: TextKey, values: Record<string, string> = {}): string {
  return languages[language][key].replace(/\{(\w+)\}/g, (whole, name: string) => values[name] ?? whole);
}

/** Число з одним знаком після коми, як заведено в мові. */
export function decimal(value: number): string {
  return number.format(value);
}

interface Named {
  readonly kind: TextKey;
  readonly number: number;
  readonly name: string | null;
}

/** Назва, яку дала людина, а якщо не дала — що це і який номер. */
export function objectName({ kind, number, name }: Named): string {
  return name || `${text(kind)} ${number}`;
}

/** Відстань: здалеку метри вже нічого не кажуть. */
export function apart(metres: number): string {
  return metres < 1000
    ? text("metres", { value: metres.toFixed(0) })
    : text("kilometres", { value: decimal(metres / 1000) });
}

interface Maneuver {
  readonly action: "keep" | "climb" | "descend" | "left" | "right" | "slower" | "faster" | "hover";
  readonly amount: number;
  readonly speed?: number | null;
}

/** «Вправо 30°», «Підйом 20 м», «Вліво 90°, до 21 м/с». */
export function maneuverName({ action, amount, speed }: Maneuver): string {
  const unit = {
    climb: "metres",
    descend: "metres",
    left: "degrees",
    right: "degrees",
    slower: "speed",
    faster: "speed",
  } as const;
  if (action === "keep" || action === "hover") return text(action);
  const name = `${text(action)} ${text(unit[action], { value: amount.toFixed(0) })}`;
  return speed ? `${name}, ${text("speed", { value: speed.toFixed(0) })}` : name;
}

/** Скільки місця займає файл. */
export function megabytes(value: number): string {
  return text("megabytes", { value: decimal(value) });
}

interface City {
  readonly name: string;
  readonly name_en?: string | null;
}

/** Назва міста мовою програми, якщо вона є на карті. */
export function cityName({ name, name_en }: City): string {
  return (language === "en" && name_en) || name;
}

/** Час польоту: 1:05. */
export function clock(seconds: number): string {
  const whole = Math.max(Math.floor(seconds + 0.001), 0);
  return `${Math.floor(whole / 60)}:${`${whole % 60}`.padStart(2, "0")}`;
}
