import { expect, test } from "vitest";
import type { Command, News } from "../link";
import { flight, messages } from "../link/samples";
import { Store } from "../state/store";

function opened() {
  const store = new Store();
  const sent: Command[] = [];
  const refused = { value: null as "not_flying" | null };
  const link = {
    send(command: Command) {
      sent.push(command);
      return Promise.resolve({ type: "reply" as const, number: sent.length, refused: refused.value });
    },
  };
  return { store, sent, refused, ready: store.open(link) };
}

test("сторінка розуміє кожне повідомлення програми", () => {
  const store = new Store();
  for (const message of [...messages, ...flight]) if (message.type !== "reply") store.receive(message as News);
  const { scene, frame, marked, problem } = store.state();
  expect(scene?.aircraft.map(({ kind }) => kind)).toEqual(["quadcopter", "wing"]);
  expect(frame).toEqual(flight.at(-1));
  expect(marked?.aircraft).toBe("a1");
  expect(problem).toBe("internal");
});

test("клік по апарату вибирає його й іде в програму", async () => {
  const { store, sent, ready } = opened();
  await ready;
  store.select("a2");
  expect(store.state().selected).toBe("a2");
  store.select(null);
  expect(store.state().selected).toBeNull();
  expect(sent).toEqual([{ type: "open" }, { type: "mark", aircraft: "a2" }]);
});

test("відмову видно, доки не вдасться наступна команда", async () => {
  const { store, refused, ready } = opened();
  await ready;
  refused.value = "not_flying";
  await store.send({ type: "pause" });
  expect(store.state().refused).toBe("not_flying");
  refused.value = null;
  await store.send({ type: "start" });
  expect(store.state().refused).toBeNull();
});

test("програма іншої версії — це проблема, а не мовчання", () => {
  const store = new Store();
  store.receive({ type: "hello", contract: 999 });
  expect(store.state().problem).toBe("other_version");
});
