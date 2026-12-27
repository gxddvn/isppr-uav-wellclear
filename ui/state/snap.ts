// До чого округлити метри, коли їх тягнуть мишею.

const STEPS = [1, 2, 5, 10, 20, 50, 100];

/** Найменший рівний крок, який помітно на екрані: здалеку тягнемо десятками метрів, зблизька — метрами. */
export function stepOf(perPixel: number): number {
  return STEPS.find((step) => step >= perPixel) ?? (STEPS.at(-1) as number);
}

export function snapped(value: number, perPixel: number, { least, most }: { least: number; most: number }): number {
  const step = stepOf(perPixel);
  return Math.min(Math.max(Math.round(value / step) * step, least), most);
}
