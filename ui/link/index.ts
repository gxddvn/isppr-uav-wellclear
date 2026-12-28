import type { Link, Listener } from "./link";

/** У вікні програми говоримо з нею, у звичайному браузері граємо записаний політ. */
export async function connect(listener: Listener): Promise<Link> {
  if (window.qt) return (await import("./program")).connectToProgram(listener);
  return (await import("./recorded")).connectToRecorded(listener);
}

export type * from "./contract";
export {
  CANNOT_HOVER,
  CONTRACT_VERSION,
  DEMOS,
  FORECAST_S,
  HIGHEST,
  NEW_ALTITUDE,
  NEW_SIZE,
  RATES,
  SAFE,
  STEP_S,
  WIDEST,
} from "./contract";
export type { Link, News } from "./link";
export { play, type Recording } from "./player";
