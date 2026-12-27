// Усі слова програми двома мовами. Яка з них зараз, каже програма: вона пам'ятає вибір і знає мову системи.

import en from "./en.json";
import uk from "./uk.json";

export type TextKey = keyof typeof uk;

export type Language = "uk" | "en";

const languages: Record<Language, Record<TextKey, string>> = { uk, en };
let now: Language = "en";
let number = numbersOf(now);

/** Далі всі слова цією мовою. Панелі треба намалювати знову, а сцену — створити заново. */
export function speak(language: Language): void {
  now = language;
  number = numbersOf(language);
}

/** Якою мовою говоримо зараз. */
export function spoken(): Language {
  return now;
}

function numbersOf(language: Language): Intl.NumberFormat {
  return new Intl.NumberFormat(language, { maximumFractionDigits: 1, minimumFractionDigits: 1 });
}

export function text(key: TextKey, values: Record<string, string> = {}): string {
  return languages[now][key].replace(/\{(\w+)\}/g, (whole, name: string) => values[name] ?? whole);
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

/** Скільки кілометрів за годину в одному метрі за секунду. Програма рахує в м/с, людям звичніші км/год. */
export const KMH = 3.6;

/** Число, як його пишуть у полі. */
export function plain(value: number): string {
  return value.toLocaleString(now, { maximumFractionDigits: 1, useGrouping: false });
}

/** Довжина шляху. */
export function distance(metres: number): string {
  return apart(metres);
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

/** «Вправо 30°», «Підйом 20 м», «Вліво 90°, до 76 км/год». */
export function maneuverName({ action, amount, speed }: Maneuver): string {
  const unit = {
    climb: "metres",
    descend: "metres",
    left: "degrees",
    right: "degrees",
    slower: "up_to_speed",
    faster: "up_to_speed",
  } as const;
  if (action === "keep" || action === "hover") return text(action);
  const fast = action === "slower" || action === "faster";
  const name = `${text(action)} ${text(unit[action], { value: (fast ? amount * KMH : amount).toFixed(0) })}`;
  return speed ? `${name}, ${text("up_to_speed", { value: (speed * KMH).toFixed(0) })}` : name;
}

/** Скільки місця займає файл. */
export function megabytes(value: number): string {
  return text("megabytes", { value: decimal(value) });
}

interface City {
  readonly name: string;
  readonly name_en?: string | null;
}

/** Назва міста чи району мовою програми, якщо вона є на карті. */
export function cityName({ name, name_en }: City): string {
  return (now === "en" && name_en) || name;
}

/** Час польоту: 1:05. */
export function clock(seconds: number): string {
  const whole = Math.max(Math.floor(seconds + 0.001), 0);
  return `${Math.floor(whole / 60)}:${`${whole % 60}`.padStart(2, "0")}`;
}
