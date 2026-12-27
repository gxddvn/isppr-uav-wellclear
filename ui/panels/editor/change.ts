import { type Reply, type Store, useStore } from "../../state";

type Change = Parameters<Store["ask"]>[0];

/** Попросити програму змінити число. Повертає відмову разом із дозволеними межами: її пояснить саме поле. */
export function useChange(): (change: Change) => Promise<Reply | null> {
  const store = useStore();
  return async (change) => {
    const reply = await store.ask(change);
    return reply?.refused ? reply : null;
  };
}
