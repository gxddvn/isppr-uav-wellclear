// Стан сторінки: останнє, що сказала програма, і вибраний апарат. Більше сторінка нічого не знає.

import {
  type AircraftNow,
  CONTRACT_VERSION,
  type Command,
  type Frame,
  type Link,
  type Marked,
  type News,
  type ProblemCode,
  type Refusal,
  type Scene,
} from "../link";
import { Smooth } from "./smooth";

export interface PageState {
  readonly scene: Scene | null;
  readonly frame: Frame | null;
  readonly selected: string | null;
  readonly marked: Marked | null;
  readonly refused: Refusal | null;
  readonly problem: ProblemCode | "other_version" | null;
}

export class Store {
  #state: PageState = { scene: null, frame: null, selected: null, marked: null, refused: null, problem: null };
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
    this.#change({ refused });
  }

  select(id: string | null): void {
    this.#change({ selected: id });
    if (id) void this.send({ type: "mark", aircraft: id });
  }

  readonly receive = (news: News): void => {
    switch (news.type) {
      case "hello":
        if (news.contract !== CONTRACT_VERSION) this.#change({ problem: "other_version" });
        break;
      case "scene":
        this.#change({ scene: news, selected: null, marked: null });
        break;
      case "frame":
        this.#smooth.add(news, performance.now());
        this.#change({ frame: news });
        break;
      case "marked":
        this.#change({ marked: news });
        break;
      case "problem":
        this.#change({ problem: news.code });
        break;
    }
  };

  #change(part: Partial<PageState>): void {
    this.#state = { ...this.#state, ...part };
    for (const listener of this.#listeners) listener();
  }
}
