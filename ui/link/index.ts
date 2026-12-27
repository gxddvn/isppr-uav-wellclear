import type { Link, Listener } from "./link";

/** У вікні програми говоримо з нею, у звичайному браузері граємо записаний політ. */
export async function connect(listener: Listener): Promise<Link> {
  if (window.qt) return (await import("./program")).connectToProgram(listener);
  return (await import("./recorded")).connectToRecorded(listener);
}

export type * from "./contract";
export { CONTRACT_VERSION, FORECAST_S, RATES, SAFE, STEP_S } from "./contract";
export type { Link, News } from "./link";
