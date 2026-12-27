// Підписи на сцені. Кожен висить біля своєї точки, а коли двом тісно, переходить на вільний бік.

import type { Point, Screen } from "./eye";

const SIDES = ["below", "above", "right", "left", "below right", "below left", "above right", "above left"] as const;
type Side = (typeof SIDES)[number];

export interface Box {
  readonly x: number; // точка на екрані, біля якої висить підпис
  readonly y: number;
  readonly width: number;
  readonly height: number;
  readonly gap: number; // відступ від точки, щоб не закрити сам предмет
  readonly body: number; // половина розміру самого предмета, 0 — його можна закривати
  readonly side: Side; // де висить зараз
  readonly must?: boolean; // показати, навіть коли тісно
}

const SPARE = 3; // точок екрана між сусідніми підписами

export interface Corners {
  readonly left: number;
  readonly top: number;
  readonly right: number;
  readonly bottom: number;
}

export function corners({ x, y, width, height, gap }: Box, side: Side): Corners {
  const left = side.endsWith("left") ? x - gap - width : side.endsWith("right") ? x + gap : x - width / 2;
  const top = side.startsWith("above") ? y - gap - height : side.startsWith("below") ? y + gap : y - height / 2;
  return { left, top, right: left + width, bottom: top + height };
}

const cross = (a: Corners, b: Corners) =>
  a.left < b.right + SPARE && b.left < a.right + SPARE && a.top < b.bottom + SPARE && b.top < a.bottom + SPARE;

const area = ({ left, top, right, bottom }: Corners) => Math.max(right - left, 0) * Math.max(bottom - top, 0);
const common = (a: Corners, b: Corners): Corners => ({
  left: Math.max(a.left, b.left),
  top: Math.max(a.top, b.top),
  right: Math.min(a.right, b.right),
  bottom: Math.min(a.bottom, b.bottom),
});

const within = (a: Corners, b: Corners) =>
  a.left >= b.left && a.top >= b.top && a.right <= b.right && a.bottom <= b.bottom;

const ANYWHERE: Corners = {
  left: Number.NEGATIVE_INFINITY,
  top: Number.NEGATIVE_INFINITY,
  right: Number.POSITIVE_INFINITY,
  bottom: Number.POSITIVE_INFINITY,
};

/**
 * З якого боку повісити кожен підпис. Перші в списку важливіші, вони вибирають раніше. null — вільного місця немає.
 * room — де їм можна бути, решту закрили панелі; busy — що там уже стоїть.
 * Доки старе місце вільне, підпис нікуди не переходить: інакше він би мигтів.
 * Коли вільного місця немає, а показати треба, вибираємо бік, де підпис закриє найменше.
 */
export function arrange(boxes: readonly Box[], room = ANYWHERE, busy: readonly Corners[] = []): (Side | null)[] {
  const bodies = boxes.map(({ x, y, body }) => ({ left: x - body, top: y - body, right: x + body, bottom: y + body }));
  const pills = [...busy];
  return boxes.map((box, index) => {
    // Від свого предмета підпис і так відступає
    const taken = [...pills, ...bodies.filter((_, owner) => owner !== index && (boxes[owner]?.body ?? 0) > 0)];
    const free = [box.side, ...SIDES].find((one) => {
      const place = corners(box, one);
      return within(place, room) && !taken.some((other) => cross(place, other));
    });
    const worse = (one: Side) => {
      const place = corners(box, one);
      const hidden = area(place) - area(common(place, room)); // стільки сховається за панеллю
      return hidden + taken.reduce((sum, other) => sum + area(common(place, other)), 0);
    };
    const least = () => [box.side, ...SIDES].reduce((best, one) => (worse(one) < worse(best) * 0.8 ? one : best));
    const side = free ?? (box.must ? least() : null);
    if (side) pills.push(corners(box, side));
    return side;
  });
}

/** Чи стоїть точка просто на чужому предметі. */
export function covered(index: number, boxes: readonly Box[]): boolean {
  const { x, y } = boxes[index] as Box;
  return boxes.some((one, owner) => owner !== index && Math.max(Math.abs(one.x - x), Math.abs(one.y - y)) < one.body);
}

export interface LabelText {
  readonly name: string;
  readonly number?: string; // рівним шрифтом, щоб не стрибало
  readonly look?: string; // класи: рівень тривоги, вибраний
}

export interface Label {
  readonly at: Point;
  readonly shift?: { readonly x: number; readonly y: number }; // на скільки точок екрана відійти від цього місця
  readonly gap: number;
  readonly body: number; // половина розміру самого предмета, точки екрана: чужі підписи його не закривають. 0 — можна
  readonly weight: number; // важливіші займають місце першими
  readonly must: boolean; // показувати, навіть коли тісно
  readonly spot?: string; // значок просто на точці: клас для scene.css
  readonly text: LabelText;
}

interface Shown {
  readonly mark: HTMLElement;
  readonly pill: HTMLElement;
  readonly name: Text;
  readonly number: HTMLElement;
  written: string;
  spot: boolean;
  side: Side;
  width: number;
  height: number;
}

export class Labels {
  readonly #container: HTMLElement;
  readonly #shown = new Map<string, Shown>();

  constructor(container: HTMLElement) {
    this.#container = container;
  }

  /** project — де на екрані точка сцени; null — позаду камери. */
  draw(
    labels: ReadonlyMap<string, Label>,
    project: (point: Point) => { x: number; y: number } | null,
    { width, height, free }: Screen,
    busy: readonly Corners[],
  ): void {
    for (const [id, { mark }] of this.#shown)
      if (!labels.has(id)) {
        mark.remove();
        this.#shown.delete(id);
      }
    const placed = [...labels]
      .sort(([, one], [, other]) => other.weight - one.weight)
      .map(([id, label]) => ({ label, shown: this.#write(id, label), pixel: moved(project(label.at), label.shift) }));
    const seen = placed.flatMap(({ label, shown, pixel }) => {
      const inside = pixel && pixel.x > -80 && pixel.x < width + 80 && pixel.y > -80 && pixel.y < height + 80;
      if (!inside) {
        shown.mark.hidden = true;
        return [];
      }
      const { gap, body, must } = label;
      return [{ shown, box: { ...pixel, gap, body, must, ...sizeOf(shown), side: shown.side } }];
    });
    const boxes = seen.map(({ box }) => box);
    const sides = arrange(boxes, free, busy);
    for (const [index, { shown, box }] of seen.entries()) {
      const side = sides[index] ?? null;
      shown.pill.hidden = side === null; // значок на точці лишається й без підпису
      shown.mark.hidden = !side && (!shown.spot || covered(index, boxes));
      shown.mark.style.zIndex = `${seen.length - index}`; // важливіше лежить зверху
      shown.mark.style.transform = `translate(${box.x}px, ${box.y}px)`;
      if (!side) continue;
      shown.side = side;
      const { left, top } = corners(box, side);
      shown.pill.style.transform = `translate(${Math.round(left - box.x)}px, ${Math.round(top - box.y)}px)`;
    }
  }

  dispose(): void {
    for (const { mark } of this.#shown.values()) mark.remove();
    this.#shown.clear();
  }

  #write(id: string, { text, spot = "" }: Label): Shown {
    const shown = this.#shown.get(id) ?? this.#create(id);
    const written = `${spot}|${text.look}|${text.name}|${text.number}`;
    if (shown.written !== written) {
      shown.spot = spot !== "";
      shown.mark.className = `mark ${spot}`;
      shown.pill.className = `label ${text.look ?? ""}`;
      shown.name.data = text.name;
      shown.number.textContent = text.number ?? "";
      if (shown.written.length !== written.length) shown.width = 0; // розмір міг змінитися, міряємо знову
      shown.written = written;
    }
    return shown;
  }

  #create(id: string): Shown {
    const mark = document.createElement("div"); // стоїть точно на предметі
    mark.className = "mark";
    mark.dataset.id = id;
    const pill = document.createElement("div");
    const name = document.createTextNode("");
    const number = document.createElement("span");
    number.className = "number";
    pill.append(name, number);
    mark.append(pill);
    this.#container.append(mark);
    const shown: Shown = { mark, pill, name, number, written: "", spot: false, side: "below", width: 0, height: 0 };
    this.#shown.set(id, shown);
    return shown;
  }
}

function moved(pixel: { x: number; y: number } | null, shift = { x: 0, y: 0 }) {
  return pixel && { x: pixel.x + shift.x, y: pixel.y + shift.y };
}

function sizeOf(shown: Shown): { width: number; height: number } {
  if (!shown.width) {
    shown.mark.hidden = shown.pill.hidden = false;
    shown.width = shown.pill.offsetWidth;
    shown.height = shown.pill.offsetHeight;
  }
  return { width: shown.width, height: shown.height };
}
