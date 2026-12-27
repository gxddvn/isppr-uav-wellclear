// Де на малюнку профілю яка мить і яка висота.

import type { Span } from "./scale";

export const EDGE = { top: 10, bottom: 22, left: 42, right: 14 }; // поле навколо малюнка: там підписи, точок екрана

export interface Plan {
  readonly width: number;
  readonly height: number;
  readonly span: Span;
  readonly highest: number;
}

export const across = ({ width, span }: Plan, time: number) =>
  EDGE.left + ((time - span.from) / (span.to - span.from)) * (width - EDGE.left - EDGE.right);
export const up = ({ height, highest }: Plan, altitude: number) =>
  height - EDGE.bottom - (Math.max(altitude, 0) / highest) * (height - EDGE.top - EDGE.bottom);
export const line = (plan: Plan, points: readonly { time: number; altitude: number }[]) =>
  points.map(({ time, altitude }) => `${across(plan, time).toFixed(1)},${up(plan, altitude).toFixed(1)}`).join(" ");
