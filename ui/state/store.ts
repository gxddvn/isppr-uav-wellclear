// Стан сторінки: останнє, що сказала програма, і вибраний апарат. Більше сторінка нічого не знає.

import {
  type AircraftNow,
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
  type Suggestions,
  type Threats,
} from "../link";
import { Smooth } from "./smooth";

export interface PageState {
  readonly scene: Scene | null;
  readonly routes: Routes["routes"];
  readonly threats: Threats["threats"];
  readonly suggestions: Suggestions["suggestions"];
  readonly events: Events["events"];
  readonly frame: Frame | null;
  readonly selected: string | null;
  readonly refused: Reply["refused"];
  readonly problem: ProblemCode | "other_version" | null;
}

export class Store {
  #state: PageState = {
    scene: null,
    routes: [],
    threats: [],
    suggestions: [],
    events: [],
    frame: null,
    selected: null,
    refused: null,
    problem: null,
  };
  #link: Link | null = null;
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

  select(id: string | null): void {
    this.#change({ selected: id });
  }

  readonly receive = (news: News): void => {
    switch (news.type) {
      case "hello":
        if (news.contract !== CONTRACT_VERSION) this.#change({ problem: "other_version" });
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
