import "@fontsource-variable/onest";
import "@fontsource/ibm-plex-mono/600.css";
import { type Colors, type ThemeName, themes } from "./colors";
import "./base.css";
import "./controls.css";

let now: Colors = themes.light;

const LETTERS = "AĄЖҒ"; // по букві з кожного файлу шрифту, потрібного назвам на карті

/**
 * Сторінка малюється після цього: назви на карті й розміри підписів рахуються один раз, і звичайний шрифт замість
 * нашого лишився б там назавжди. Файли лежать у програмі, тож чекати кілька мілісекунд.
 */
export async function fontsLoaded(): Promise<void> {
  const fonts = ['500 14px "Onest Variable"', '600 14px "IBM Plex Mono"'];
  await Promise.allSettled(fonts.map((font) => document.fonts.load(font, LETTERS)));
}

/** Кольори теперішньої теми, для сцени. Панелі беруть ті самі зі змінних CSS. */
export function colors(): Colors {
  return now;
}

/** Уся різниця між темами — цей набір. Сцену після зміни треба створити заново. */
export function applyTheme(root: HTMLElement, name: ThemeName): void {
  now = themes[name];
  for (const [color, value] of Object.entries(now)) root.style.setProperty(`--${dashed(color)}`, value);
  root.style.colorScheme = name === "blue" ? "dark" : "light"; // яких кольорів прокрутка й стрілки списків
}

function dashed(name: string): string {
  return name.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`);
}

export type { Colors, ThemeName } from "./colors";
export { themes } from "./colors";
export { Button, LevelMark, NumberField, Segments } from "./controls";
export { Icon, type IconName } from "./icons";
