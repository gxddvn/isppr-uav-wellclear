// Стан сторінки: останнє, що сказала програма, і вибраний апарат. Більше сторінка нічого не знає.

import {
  type AircraftNow,
  type CitiesNow,
  CONTRACT_VERSION,
  type Command,
  type Events,
  type Frame,
  type Link,
  type News,
  type ProblemCode,
  type Reply,
  type Routes,
  type Scene,
  type SettingsNow,
  type Suggestions,
  type Threats,
} from "../link";
import { Smooth } from "./smooth";

/** whole — уся сцена, follow — вибраний апарат, free — людина рухає камеру сама. */
export type CameraMode = "whole" | "follow" | "free";
export type CameraWish = "whole" | "follow" | "north";

/** Скільки точок екрана від кожного краю вікна закрили панелі. */
export interface Covered {
  readonly left: number;
  readonly top: number;
  readonly right: number;
  readonly bottom: number;
}

export interface PageState {
  readonly settings: SettingsNow | null;
  readonly cities: CitiesNow["cities"]; // карти, які вже є на цьому комп'ютері
  readonly scene: Scene | null;
  readonly routes: Routes["routes"];
  readonly threats: Threats["threats"];
  readonly suggestions: Suggestions["suggestions"];
  readonly events: Events["events"];
  readonly frame: Frame | null;
  readonly selected: string | null;
  readonly held: string | null; // чию пораду зараз читають: панель не перескакує на іншу
  readonly camera: { readonly mode: CameraMode; readonly course: number };
  readonly covered: Covered;
  readonly refused: Reply["refused"];
  readonly problem: ProblemCode | "other_version" | null;
}

export class Store {
  #state: PageState = {
    settings: null,
    cities: [],
    scene: null,
    routes: [],
    threats: [],
    suggestions: [],
    events: [],
    frame: null,
    selected: null,
    held: null,
    camera: { mode: "whole", course: 0 },
    covered: { left: 0, top: 0, right: 0, bottom: 0 },
    refused: null,
    problem: null,
  };
  #link: Link | null = null;
  #rewindTo: number | null = null;
  #steer: ((wish: CameraWish) => void) | null = null;
  readonly #smooth = new Smooth();
  readonly #listeners = new Set<() => void>();

  readonly state = (): PageState => this.#state;

  readonly subscribe = (listener: () => void): (() => void) => {
    this.#listeners.add(listener);
    return () => this.#listeners.delete(listener);
  };

  /** Де апарати просто зараз, між знімками. Для сцени: вона питає щокадру. */
  aircraftAt(moment: number): readonly AircraftNow[] {
    return this.#smooth.at(moment);
  }

  /** І яка це секунда польоту. */
  timeAt(moment: number): number {
    return this.#smooth.time(moment);
  }

  async open(link: Link): Promise<void> {
    this.#link = link;
    await this.send({ type: "open" });
  }

  async send(command: Command): Promise<void> {
    if (!this.#link) return;
    const { refused } = await this.#link.send(command);
    // Команда вдалася — отже, попередня помилка вже позаду. Іншу версію програми це не виправить
    const { problem } = this.#state;
    this.#change({ refused, problem: refused || problem === "other_version" ? problem : null });
  }

  /** Перемотка, доки тягнуть повзунок: наступну мить просимо, коли показано попередню, інакше черга росте. */
  async rewind(time: number): Promise<void> {
    const waiting = this.#rewindTo !== null;
    this.#rewindTo = time;
    if (waiting) return;
    while (this.#rewindTo !== null) {
      const next: number = this.#rewindTo;
      await this.send({ type: "rewind", time: next });
      if (this.#rewindTo === next) this.#rewindTo = null;
    }
  }

  select(id: string | null): void {
    this.#change({ selected: id });
  }

  hold(id: string | null): void {
    if (this.#state.held !== id) this.#change({ held: id });
  }

  /** Панелі просять камеру, а рухає її сцена. */
  look(wish: CameraWish): void {
    this.#steer?.(wish);
  }

  /** Сцена бере камеру на себе. Повертає, як її віддати. */
  steers(steer: (wish: CameraWish) => void): () => void {
    this.#steer = steer;
    return () => {
      this.#steer = null;
    };
  }

  /** Панелі кажуть, скільки місця лишили сцені. */
  cover(covered: Covered): void {
    const { covered: before } = this.#state;
    const same = (["left", "top", "right", "bottom"] as const).every((side) => before[side] === covered[side]);
    if (!same) this.#change({ covered });
  }

  /** Сцена каже, куди зараз дивиться камера. */
  cameraIs(mode: CameraMode, course: number): void {
    const { camera } = this.#state;
    const rounded = Math.round(course) % 360;
    if (camera.mode !== mode || camera.course !== rounded) this.#change({ camera: { mode, course: rounded } });
  }

  readonly receive = (news: News): void => {
    switch (news.type) {
      case "hello":
        if (news.contract !== CONTRACT_VERSION) this.#change({ problem: "other_version" });
        break;
      case "settings":
        this.#change({ settings: news });
        break;
      case "cities":
        this.#change({ cities: news.cities });
        break;
      case "scene":
        this.#change({ scene: news, selected: this.#stillThere(news) });
        break;
      case "routes":
        this.#change({ routes: news.routes });
        break;
      case "threats":
        this.#change({ threats: news.threats });
        break;
      case "suggestions":
        this.#change({ suggestions: news.suggestions });
        break;
      case "events":
        this.#change({ events: news.events });
        break;
      case "frame":
        this.#smooth.add(news, performance.now());
        this.#change({ frame: news });
        break;
      case "problem":
        this.#change({ problem: news.code });
        break;
    }
  };

  /** Вибраний об'єкт, якщо після зміни сцени він на ній лишився. */
  #stillThere({ scenario }: Scene): string | null {
    const { selected } = this.#state;
    return [...scenario.aircraft, ...scenario.obstacles].some(({ id }) => id === selected) ? selected : null;
  }

  #change(part: Partial<PageState>): void {
    this.#state = { ...this.#state, ...part };
    for (const listener of this.#listeners) listener();
  }
}
