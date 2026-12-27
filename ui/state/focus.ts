import type { Aircraft, Event, Obstacle } from "../link";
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

/** Кому зараз потрібне рішення: вибраному, якщо йому щось загрожує, інакше найтерміновішому. null — усім спокійно. */
export function concernOf(state: PageState): Aircraft | null {
  const { selected, scene, suggestions, threats } = state;
  const aircraft = scene?.scenario.aircraft ?? [];
  const troubled = threats.flatMap(({ one, other }) => [one, other]);
  const own = selected && (troubled.includes(selected) || suggestions.some(({ id }) => id === selected));
  if (own) return aircraft.find(({ id }) => id === selected) ?? null;
  const urgent = troubled.find((id) => suggestions.some((one) => one.id === id)) ?? troubled[0];
  return aircraft.find(({ id }) => id === urgent) ?? null;
}

/** Що апарат робить просто зараз не за маршрутом. null — летить як летів. */
export function maneuverOf({ events }: PageState, aircraft: string): Event | null {
  const last = events.findLast(({ one, code }) => one === aircraft && (code === "maneuver" || code === "return"));
  return last?.code === "maneuver" ? last : null;
}
