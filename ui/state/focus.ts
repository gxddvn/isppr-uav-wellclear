import type { Aircraft, Obstacle } from "../link";
import type { PageState } from "./store";

const MANNED = ["plane", "helicopter"];

/** Про кого зараз говорять панелі: вибраний апарат, інакше той дрон, якому найгірше, інакше перший. */
export function focusOf({ selected, scene, suggestions, threats }: PageState): Aircraft | null {
  const aircraft = scene?.scenario.aircraft ?? [];
  const urgent = threats.find(({ one }) => suggestions.some(({ id }) => id === one)) ?? threats[0];
  return (
    aircraft.find(({ id }) => id === selected) ??
    aircraft.find(({ id }) => id === urgent?.one) ??
    aircraft.find(({ kind }) => !MANNED.includes(kind)) ??
    aircraft[0] ??
    null
  );
}

/** Апарат або перешкода за номером. */
export function objectOf({ scene }: PageState, id: string | null): Aircraft | Obstacle | null {
  if (!scene || !id) return null;
  const { aircraft, obstacles } = scene.scenario;
  return aircraft.find((one) => one.id === id) ?? obstacles.find((one) => one.id === id) ?? null;
}
