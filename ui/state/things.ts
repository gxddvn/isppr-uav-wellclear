// Що можна поставити на сцену.

import type { Aircraft, Obstacle } from "../link";

export type Thing = Aircraft["kind"] | Obstacle["kind"];

const FLYING: readonly Thing[] = ["quadcopter", "fpv", "wing", "plane", "helicopter"];

export function isAircraft(kind: Thing): kind is Aircraft["kind"] {
  return FLYING.includes(kind);
}

/** Що є в списку моделей. Циліндрів і сфер у ньому немає: вони бувають лише у файлах старої програми. */
export const LISTED: readonly Thing[] = [...FLYING, "tower", "mast", "crane", "zone"];
