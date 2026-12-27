// Як виглядає кожен рівень тривоги на сцені. Колір — не єдина ознака: що небезпечніше, то лінія суцільніша й товща.

import type { Level } from "../state";
import { type Colors, colors } from "../theme";
import type { PathLook } from "./path";

export const LEVELS: readonly Level[] = ["calm", "warning", "danger", "violation", "critical"];

interface Style {
  readonly line: keyof Colors;
  readonly fill: keyof Colors;
  readonly width: number;
  readonly dash?: readonly [number, number];
  readonly strength?: number;
  readonly filled: number; // непрозорість зони
}

const STYLES: Record<Level, Style> = {
  calm: { line: "other", fill: "other", width: 1.2, strength: 0.4, filled: 0.03 },
  warning: { line: "warning", fill: "warningFill", width: 2, dash: [9, 6], filled: 0.17 },
  danger: { line: "danger", fill: "dangerFill", width: 2.5, filled: 0.12 },
  violation: { line: "danger", fill: "dangerFill", width: 4, filled: 0.24 },
  critical: { line: "critical", fill: "criticalFill", width: 5, filled: 0.34 },
};

export function edgeOf(level: Level): PathLook {
  const { line, width, dash, strength } = STYLES[level];
  return { color: colors()[line], width, ...(dash ? { dash } : {}), ...(strength ? { strength } : {}) };
}

export function fillOf(level: Level): { color: string; opacity: number } {
  const { fill, filled } = STYLES[level];
  return { color: colors()[fill], opacity: filled };
}

export function lineColor(level: Level): string {
  return colors()[STYLES[level].line];
}

export function worse(one: Level, other: Level | undefined): Level {
  return other && LEVELS.indexOf(other) > LEVELS.indexOf(one) ? other : one;
}
