// Єдине місце, де осі програми стають осями three.js: там y — вгору, а північ — у бік мінус z.

import type { Vector3 } from "three";

export function place(target: Vector3, at: { x: number; y: number; altitude: number }): Vector3 {
  return target.set(at.x, at.altitude, -at.y);
}

/** Поворот моделі, яка дивиться на північ. */
export function heading(course: number): number {
  return (-course * Math.PI) / 180;
}
