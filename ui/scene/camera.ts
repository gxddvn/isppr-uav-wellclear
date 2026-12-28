// Камера: миша, тачпад, три режими й плавний рух. Де саме стати, рахує eye.ts.

import type { CameraMode } from "../state";
import type { Grip } from "./editing";
import {
  allowed,
  between,
  dragged,
  type Eye,
  fitAll,
  fitBest,
  lookingAt,
  PITCH,
  type Pixel,
  type Point,
  type Screen,
  seesAll,
  turned,
  zoomed,
} from "./eye";

const CLICK_PIXELS = 5; // більший рух миші між натисканням і відпусканням — уже не клік
const MARGIN = { x: 95, y: 60 }; // точок екрана від краю до крайнього апарата: там ще підпис
const LEAST_MARGIN = { x: 20, y: 20 }; // апарат ближче до краю — час відійти далі
const WHEEL = 0.0015; // наскільки далі за одну одиницю прокрутки: одна поділка колеса — це близько 17 %
const PINCH = 0.01; // те саме для двох пальців, які розводять
const LINE = 16; // деякі миші міряють прокрутку рядками
const MOST_WHEEL = 300;
const SETTLE_MS = 110; // за стільки проходимо дві третини шляху до нового місця
const CHECK_MS = 400; // так часто перевіряємо, чи ніхто не вилетів за край
const FRESH_MS = 1000; // щойно попросили показати все: можна повернути карту, як зручніше
const TURN_ANYWAY = 0.5; // а далі карта сама не крутиться, хіба що сцена стане вдвічі більшою
const NOTHING: Eye = { x: 0, y: 0, distance: 3000, course: 0, pitch: PITCH.usual }; // сцена порожня: видно місто
const FOLLOWED = 900; // з такої відстані дивимося на апарат, за яким щойно почали стежити, метри

/** Що треба бачити. */
export interface Subject {
  readonly all: () => readonly Point[];
  readonly followed: readonly Point[]; // за ким стежимо; далі ті, хто йому загрожує
}

/** Звідки дивилися: щоб нова сцена почала з того самого місця. */
export interface Memory {
  readonly mode: CameraMode;
  readonly eye: Eye | null;
  readonly target: Eye | null;
  readonly zoom: number;
}

export interface Wishes {
  clicked(at: Pixel): void;
  taken(at: Pixel): Grip | null; // за що взялися мишею. null — за карту
  dropped(at: Pixel): void; // натиснули деінде, а відпустили над сценою
  changed(mode: CameraMode, course: number): void;
}

export class Camera {
  readonly #element: HTMLElement;
  readonly #wishes: Wishes;
  readonly #stop = new AbortController();
  #screen: Screen;
  #eye: Eye | null = null; // null — ще не знаємо, на що дивитися
  #target: Eye | null = null; // куди пливе камера
  #mode: CameraMode = "whole";
  #stale = true; // треба знову вмістити всю сцену
  #askedAt: number | null = null; // коли попросили показати все. null — щойно
  #zoom = FOLLOWED; // як далеко людина хоче бути від апарата, за яким стежить
  #pressed: { at: Pixel; last: Pixel; turning: boolean; moved: boolean; grip: Grip | null } | null = null;
  #pinched = 1; // як широко розведено пальці у щипку, рахуючи від його початку
  #drawnAt = 0;
  #checkedAt = 0;
  cursor: Pixel | null = null;

  constructor(element: HTMLElement, screen: Screen, wishes: Wishes, memory: Memory | null = null) {
    this.#element = element;
    this.#screen = screen;
    this.#wishes = wishes;
    if (memory) {
      this.#mode = memory.mode;
      this.#eye = memory.eye;
      this.#target = memory.target;
      this.#zoom = memory.zoom;
      this.#askedAt = Number.NEGATIVE_INFINITY; // про «показати все» просили давно: карту вже не крутимо
    }
    const { signal } = this.#stop;
    element.addEventListener("pointerdown", this.#press, { signal });
    element.addEventListener("pointermove", this.#move, { signal });
    element.addEventListener("pointerup", this.#release, { signal });
    element.addEventListener("pointercancel", this.#cancel, { signal });
    element.addEventListener("pointerleave", () => (this.cursor = null), { signal });
    element.addEventListener("wheel", this.#wheel, { signal, passive: false });
    for (const name of ["gesturestart", "gesturechange"]) element.addEventListener(name, this.#pinch, { signal });
    element.addEventListener("contextmenu", (event) => event.preventDefault(), { signal });
  }

  dispose(): Memory {
    this.#stop.abort();
    return { mode: this.#mode, eye: this.#eye, target: this.#target, zoom: this.#zoom };
  }

  get dragging(): boolean {
    return this.#pressed?.moved ?? false;
  }

  resize(screen: Screen): void {
    this.#screen = screen;
    this.#stale = true;
  }

  /** Сцена змінилася: якщо показуємо її всю, місце треба шукати знову. */
  refit(): void {
    this.#stale = true;
  }

  look(mode: CameraMode): void {
    if (mode === "whole") {
      this.#stale = true;
      this.#askedAt = null;
    }
    if (mode === "follow" && this.#mode !== "follow")
      this.#zoom = Math.min(this.#target?.distance ?? FOLLOWED, FOLLOWED);
    this.#mode = mode;
    this.#tell();
  }

  /** Сцену правлять: камера більше не їздить сама. */
  stay(): void {
    if (this.#mode === "whole" && this.#askedAt === null) return; // нової сцени ще й не показали
    if (this.#mode !== "free" && this.#target) this.#put(this.#target, "free", false);
  }

  /** Відпустити те, що тягнуть, і лишити його, де було. Каже, чи було що. */
  letGo(): boolean {
    const grip = this.#pressed?.moved ? this.#pressed.grip : null;
    grip?.cancel();
    if (grip) this.#pressed = null;
    return grip !== null;
  }

  /** Північ угору. */
  north(): void {
    if (!this.#target) return;
    this.#mode = this.#mode === "follow" ? "follow" : "free";
    this.#target = { ...this.#target, course: 0 };
    this.#tell();
  }

  /** Звідки дивитися в цьому кадрі. */
  at(moment: number, subject: Subject): Eye | null {
    this.#aim(moment, subject);
    if (!this.#target) return null;
    const passed = moment - this.#drawnAt;
    this.#drawnAt = moment;
    this.#eye = this.#eye ? between(this.#eye, this.#target, 1 - Math.exp(-passed / SETTLE_MS)) : this.#target;
    return this.#eye;
  }

  #aim(moment: number, { all, followed }: Subject): void {
    if (this.#mode === "follow" && this.#target) {
      if (followed[0]) this.#target = this.#follow(this.#target, followed);
      else this.#put(this.#target, "free", false); // вибір зняли або апарата вже немає
    }
    if (this.#mode !== "whole" || (!this.#stale && moment - this.#checkedAt < CHECK_MS)) return;
    this.#checkedAt = moment;
    const points = all();
    this.#askedAt ??= moment;
    if (!points.length) {
      if (this.#stale || !this.#target) this.#target = NOTHING;
      this.#stale = false;
      return;
    }
    if (!this.#stale && this.#target && seesAll(this.#target, points, this.#screen, LEAST_MARGIN)) return;
    this.#stale = false;
    const fresh = !this.#target || moment - this.#askedAt < FRESH_MS;
    const kept = fresh ? undefined : { course: this.#target?.course ?? 0, worth: TURN_ANYWAY };
    this.#target = fitBest(points, PITCH.usual, this.#screen, MARGIN, kept);
    this.#tell();
  }

  /** Апарат посередині, а коли до нього хтось летить, то видно обох. */
  #follow(target: Eye, followed: readonly Point[]): Eye {
    const close = allowed(lookingAt(followed[0] as Point, this.#zoom, target));
    if (followed.length === 1 || seesAll(close, followed, this.#screen, MARGIN)) return close;
    const wide = fitAll(followed, target, this.#screen, MARGIN);
    return wide.distance > close.distance ? wide : { ...wide, distance: close.distance };
  }

  /** Людина сама поставила камеру. */
  #put(eye: Eye, mode: CameraMode, atOnce = true): void {
    this.#target = eye;
    if (atOnce) this.#eye = eye;
    this.#mode = mode;
    this.#tell();
  }

  #tell(): void {
    this.#wishes.changed(this.#mode, this.#target?.course ?? 0);
  }

  readonly #press = (event: PointerEvent): void => {
    if (event.button > 2) return;
    this.#element.setPointerCapture(event.pointerId);
    const at = { x: event.offsetX, y: event.offsetY };
    const turning = event.button !== 0 || event.ctrlKey || event.shiftKey;
    this.#pressed = { at, last: at, turning, moved: false, grip: turning ? null : this.#wishes.taken(at) };
  };

  readonly #move = (event: PointerEvent): void => {
    const now = { x: event.offsetX, y: event.offsetY };
    this.cursor = now;
    const pressed = this.#pressed;
    if (!pressed || !this.#eye) return;
    pressed.moved ||= Math.hypot(now.x - pressed.at.x, now.y - pressed.at.y) > CLICK_PIXELS;
    if (!pressed.moved) return;
    if (pressed.grip) {
      this.stay();
      pressed.grip.move(now);
      return;
    }
    if (pressed.turning) {
      const eye = turned(this.#eye, now.x - pressed.last.x, now.y - pressed.last.y);
      this.#put(eye, this.#mode === "follow" ? "follow" : "free");
    } else this.#put(dragged(this.#eye, pressed.last, now, this.#screen), "free");
    pressed.last = now;
  };

  readonly #release = (event: PointerEvent): void => {
    const pressed = this.#pressed;
    this.#pressed = null;
    if (!pressed) this.#wishes.dropped({ x: event.offsetX, y: event.offsetY });
    else if (pressed.moved) pressed.grip?.drop();
    else if (!pressed.turning) this.#wishes.clicked(pressed.at);
  };

  readonly #cancel = (): void => {
    this.#pressed?.grip?.cancel();
    this.#pressed = null;
  };

  readonly #wheel = (event: WheelEvent): void => {
    event.preventDefault(); // інакше два пальці збільшували б усю сторінку
    // Рух убік не наближає: на тачпаді пальці ніколи не йдуть рівно
    const scrolled = event.deltaY * (event.deltaMode === WheelEvent.DOM_DELTA_LINE ? LINE : 1);
    if (!scrolled) return;
    const times = Math.exp(
      Math.min(Math.max(scrolled, -MOST_WHEEL), MOST_WHEEL) * (event.ctrlKey ? PINCH : WHEEL), // ctrl — це щипок
    );
    this.#zoomBy(times, { x: event.offsetX, y: event.offsetY });
  };

  /** Safari про щипок каже окремою подією, а не колесом. scale — у скільки разів розвели пальці від початку. */
  readonly #pinch = (event: Event): void => {
    event.preventDefault();
    const { scale, clientX, clientY } = event as Event & { scale: number; clientX: number; clientY: number };
    const times = event.type === "gesturestart" ? 1 : this.#pinched / scale;
    this.#pinched = scale;
    const { left, top } = this.#element.getBoundingClientRect();
    if (times !== 1) this.#zoomBy(times, { x: clientX - left, y: clientY - top });
  };

  #zoomBy(times: number, cursor: Pixel): void {
    if (!this.#target) return;
    if (this.#mode === "follow") {
      this.#zoom = zoomed({ ...this.#target, distance: this.#zoom }, times, this.#screen).distance;
      return;
    }
    this.#put(zoomed(this.#target, times, this.#screen, cursor), "free", false);
  }
}
