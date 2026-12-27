// Моделі апаратів і перешкод. Їх побудовано кодом: чужих файлів немає, отже немає й чужих ліцензій.

import type { Group } from "three";
import type { Kind, Obstacle } from "../../state";
import { colors } from "../../theme";
import { aircraft } from "./aircraft";
import { crane, mast, tower } from "./obstacles";

export { SIZE } from "./aircraft";

export function aircraftModel(kind: Kind): Group {
  const { route, hull, carbon, metal, glass, tail, other } = colors();
  return aircraft(kind, {
    drone: { color: route },
    white: { color: hull },
    dark: { color: carbon },
    metal: { color: metal },
    glass: { color: glass },
    accent: { color: tail },
    air: { color: route, opacity: 0.24 },
    spin: { color: other, opacity: 0.2 },
  });
}

const built = { tower, mast, crane } as const;

/** null — у цієї перешкоди немає моделі, лише форма. */
export function obstacleModel(obstacle: Obstacle): Group | null {
  if (!(obstacle.kind in built)) return null;
  const { steel, metal, zone } = colors();
  return built[obstacle.kind as keyof typeof built](obstacle, {
    frame: { color: steel, glow: 0.35 },
    fill: { color: steel, opacity: 0.5, glow: 0.35 },
    weight: { color: metal },
    lamp: { color: zone, glow: 0.6 },
  });
}
