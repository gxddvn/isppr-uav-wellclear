import type { Aircraft, Event, Obstacle } from "../link";
import type { PageState } from "./store";

const MANNED = ["plane", "helicopter"];

/** Про кого зараз говорять панелі: вибраний апарат, інакше той, кому потрібне рішення, інакше перший дрон. */
export function focusOf(state: PageState): Aircraft | null {
  const aircraft = state.scene?.scenario.aircraft ?? [];
  return (
    aircraft.find(({ id }) => id === state.selected) ??
    concernOf(state) ??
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

const both = (threats: PageState["threats"]) => threats.flatMap(({ one, other }) => [one, other]);

/**
 * Якому дронові зараз потрібне рішення. null — усім спокійно.
 *
 * Спершу вибраному. Якщо вибрано літак, то дронові, якому він загрожує: літакові ми не радимо. Далі тому, чию пораду
 * саме читають, а тоді найтерміновішому.
 */
export function concernOf({ selected, held, scene, suggestions, threats }: PageState): Aircraft | null {
  const aircraft = scene?.scenario.aircraft ?? [];
  const advised = (id: string) => suggestions.some((one) => one.id === id);
  const drone = (id: string) => aircraft.some((one) => one.id === id && !MANNED.includes(one.kind));
  const own = both(threats.filter(({ one, other }) => one === selected || other === selected));
  const troubled = both(threats);
  const chosen = own.find((id) => id === selected && drone(id)) ?? own.find(advised) ?? own.find(drone);
  const id = chosen ?? troubled.find((one) => one === held && advised(one)) ?? troubled.find(advised);
  return aircraft.find((one) => one.id === (id ?? troubled.find(drone))) ?? null;
}

/** Що апарат робить просто зараз не за маршрутом. null — летить як летів. */
export function maneuverOf({ events }: PageState, aircraft: string): Event | null {
  const last = events.findLast(({ one, code }) => one === aircraft && (code === "maneuver" || code === "return"));
  return last?.code === "maneuver" ? last : null;
}

/** Чи пораду цьому дронові відхилили, а загроза з того часу не зросла. */
export function declinedOf({ events }: PageState, drone: string): boolean {
  const last = events.findLast(
    ({ one, other, code }) => (one === drone || other === drone) && (code === "decline" || code === "threat"),
  );
  return last?.code === "decline";
}
