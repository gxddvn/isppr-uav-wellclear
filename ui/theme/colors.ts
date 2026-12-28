// Кольори двох тем з design/ui-concept. Панелі беруть їх зі змінних CSS, сцена — звідси, інших кольорів у коді немає.
// Червоний і жовтий — лише для тривог. Рівень видно ще й формою: значком, пунктиром, словом.

const light = {
  // картки, текст і кнопки
  card: "#ffffff",
  cardEdge: "#e1e8ec",
  shadow: "rgb(22 40 58 / 14%)",
  soft: "#edf1f9",
  softHover: "#dfe7f5",
  edge: "#8b9aa7",
  text: "#16283a",
  muted: "#51626f",
  main: "#1746c0",
  mainHover: "#123a9f",
  onMain: "#ffffff",
  chosen: "#ffffff",
  onChosen: "#16283a",
  advice: "#0b7f58",
  onAdvice: "#ffffff",
  // рівні тривоги: колір напису чи лінії, заливка і напис на ній
  warning: "#8a5a00",
  warningFill: "#ffc83d",
  onWarning: "#16283a",
  danger: "#c22525",
  dangerFill: "#c22525",
  onDanger: "#ffffff",
  critical: "#7d0b1e",
  criticalFill: "#7d0b1e",
  onCritical: "#ffffff",
  // карта
  sky: "#cfe3f1",
  haze: "#eef4f7",
  land: "#f2f5f6",
  buildings: "#e1e6e8",
  water: "#a9d6ee",
  forest: "#e2ecdf",
  park: "#dcebd4",
  road: "#ffffff",
  roadMajor: "#d8e1ea",
  roadEdge: "#c3ced5",
  path: "#d3dbdf",
  rail: "#b3bfc7",
  grid: "#b9cbdc",
  district: "#5f7488",
  mapText: "#51626f",
  waterText: "#2c6c92",
  // політ
  route: "#1746c0",
  other: "#51626f",
  zone: "#d1491b",
  steel: "#4c5d6b",
  ground: "#16283a",
  // моделі
  hull: "#e6ecf1",
  carbon: "#33424f",
  metal: "#8b9aa7",
  glass: "#47647c",
  tail: "#51626f",
};

export type Colors = Readonly<typeof light>;

const blue: Colors = {
  card: "#1238a8",
  cardEdge: "#ffffff",
  shadow: "rgb(4 16 60 / 30%)",
  soft: "#2450c4",
  softHover: "#2f5cd2",
  edge: "#a9bef5",
  text: "#ffffff",
  muted: "#d3ddfa",
  main: "#ffffff",
  mainHover: "#dfe7ff",
  onMain: "#1238a8",
  chosen: "#ffffff",
  onChosen: "#1238a8",
  advice: "#ffe45c",
  onAdvice: "#10277a",
  warning: "#ffb454",
  warningFill: "#ffb454",
  onWarning: "#10277a",
  danger: "#ffc4ba",
  dangerFill: "#ffc4ba",
  onDanger: "#8a1010",
  critical: "#ffa191",
  criticalFill: "#ff8f7c",
  onCritical: "#4a0610",
  sky: "#0f319c",
  haze: "#1a45bd",
  land: "#1540b8",
  buildings: "#1a4ac6",
  water: "#1138a4",
  forest: "#1643bb",
  park: "#1846bf",
  road: "#6f92ea",
  roadMajor: "#a9bef5",
  roadEdge: "#1540b8",
  path: "#2f5cd2",
  rail: "#4a73dc",
  grid: "#4a73dc",
  district: "#a9bef5",
  mapText: "#d3ddfa",
  waterText: "#a9bef5",
  route: "#ffffff",
  other: "#d3ddfa",
  zone: "#ffffff",
  steel: "#ffffff",
  ground: "#081f6b",
  hull: "#c9d6fa",
  carbon: "#0c2a80",
  metal: "#a9bef5",
  glass: "#3c66d6",
  tail: "#5f86e6",
};

export const themes = { light, blue } as const;
export type ThemeName = keyof typeof themes;

/** Кольори теми як змінні CSS: --land, --card-edge і решта. */
export function variables(name: ThemeName): [name: string, color: string][] {
  const dashed = (color: string) => color.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`);
  return Object.entries(themes[name]).map(([color, value]) => [`--${dashed(color)}`, value]);
}
