// Кольори одні для панелей і для сцени: панелі беруть їх зі змінних CSS, сцена — звідси.
// Світла тема з design/ui-concept. Синя тема й шрифти — UW-UI-002, UW-SCN-006.

export const colors = {
  card: "#ffffff",
  text: "#16283a",
  main: "#1746c0",
  advice: "#0b7f58",
  danger: "#c22525",
  land: "#f2f5f6",
  grid: "#d5dde1",
  gridMain: "#b4c1c8",
} as const;

export function applyColors(root: HTMLElement): void {
  for (const [name, value] of Object.entries(colors)) root.style.setProperty(`--${name}`, value);
}
