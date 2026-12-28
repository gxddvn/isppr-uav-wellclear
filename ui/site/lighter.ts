// Легша карта для прев'ю. Від неї залежить, як швидко відкриється сторінка: решта важить удесятеро менше.
//
// Польоти займають кілька кілометрів посеред Києва, тож лишаємо весь Київ, але стежки й проїзди — лише під польотами,
// а будинки — доки їх видно. Точність півметра: з висоти польоту різниці немає.

import type { About, Item } from "../scene/map/city";

export const STEP = 0.5; // метри
export const MIDDLE = { x: 500, y: 1500 }; // посередині п'яти польотів, метри від центру Києва
const NEAR = { small: 7000, buildings: 11_000 }; // далі від середини цього не лишаємо, метри
const SMALL = ["footway", "path", "steps", "cycleway", "bridleway", "service", "track"];

type Steps = readonly number[];

/** Рядки файлу міста — ті самі, але коротші. Будова файлу не міняється. */
export function lighter(rows: readonly string[]): string[] {
  const [first = "{}", ...layers] = rows.filter(Boolean);
  const about = JSON.parse(first) as About;
  const { step } = about;
  /** least — з меншої кількості точок лінії чи контуру вже не вийде. */
  const rougher = (lines: readonly Steps[], least: number) =>
    lines.map((line) => rounded(line, step / STEP)).filter(({ length }) => length >= least * 2);
  const reaches = ([x = 0, y = 0]: Steps, away: number) => Math.hypot(x * step - MIDDLE.x, y * step - MIDDLE.y) < away;

  const districts = about.districts.map((one) => ({ ...one, contours: rougher(one.contours, 3) }));
  const written = [JSON.stringify({ ...about, step: STEP, border: rougher(about.border, 3), districts })];
  for (const row of layers) {
    const { layer, items } = JSON.parse(row) as { layer: string; items: Item[] };
    const away = (item: Item) =>
      layer === "buildings" ? NEAR.buildings : SMALL.includes(item.kind ?? "") ? NEAR.small : Number.POSITIVE_INFINITY;
    const kept = items.flatMap((item): Item[] => {
      if (item.contours) {
        const contours = reaches(item.contours[0] ?? [], away(item)) ? rougher(item.contours, 3) : [];
        return contours.length ? [{ ...item, contours }] : [];
      }
      const lines = rougher(
        (item.lines ?? []).filter((line) => reaches(line, away(item))),
        2,
      );
      return lines.length ? [{ ...item, lines }] : [];
    });
    written.push(JSON.stringify({ layer, items: kept }));
  }
  return written;
}

/** Та сама лінія більшими кроками. Округлюємо місця, а не самі кроки: інакше похибка росла б уздовж лінії. */
function rounded(steps: Steps, times: number): number[] {
  const line: number[] = [];
  let [x, y, lastX, lastY] = [0, 0, 0, 0];
  for (let index = 0; index + 1 < steps.length; index += 2) {
    x += steps[index] as number;
    y += steps[index + 1] as number;
    const [nowX, nowY] = [Math.round(x * times), Math.round(y * times)];
    if (index && nowX === lastX && nowY === lastY) continue;
    line.push(nowX - lastX, nowY - lastY);
    [lastX, lastY] = [nowX, nowY];
  }
  return line;
}
