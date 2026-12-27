// Розмова з програмою: на кожну команду приходить відповідь з її номером, решта повідомлень — новини.

import type { Command, PageMessage, ProgramMessage, Reply } from "./contract";

export type News = Exclude<ProgramMessage, Reply>;
export type Listener = (news: News) => void;

export interface Link {
  send(command: Command): Promise<Reply>;
}

/** Рахує номери команд і роздає відповіді. Як саме ходять повідомлення, знає той, хто дав post. */
export class Conversation implements Link {
  #last = 0;
  readonly #waiting = new Map<number, (reply: Reply) => void>();
  readonly #post: (message: PageMessage) => void;
  readonly #listener: Listener;

  constructor(post: (message: PageMessage) => void, listener: Listener) {
    this.#post = post;
    this.#listener = listener;
  }

  send(command: Command): Promise<Reply> {
    const number = ++this.#last;
    return new Promise((resolve) => {
      this.#waiting.set(number, resolve);
      this.#post({ number, command });
    });
  }

  receive(message: ProgramMessage): void {
    if (message.type !== "reply") {
      this.#listener(message);
      return;
    }
    this.#waiting.get(message.number)?.(message);
    this.#waiting.delete(message.number);
  }
}
