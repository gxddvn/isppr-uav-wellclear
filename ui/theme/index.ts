import { type Colors, type ThemeName, themes } from "./colors";
import "./base.css";
import "./controls.css";

let now: Colors = themes.light;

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
export { Button, LevelMark, Segments } from "./controls";
export { Icon, type IconName } from "./icons";
