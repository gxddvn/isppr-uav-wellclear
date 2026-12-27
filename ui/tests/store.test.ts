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
      const nothing = { least: null, most: null, created: null };
      return Promise.resolve({ type: "reply" as const, number: sent.length, refused: refused.value, ...nothing });
    },
  };
  return { store, sent, refused, ready: store.open(link) };
}

test("сторінка розуміє кожне повідомлення програми", () => {
  const store = new Store();
  for (const message of [...messages, ...flight]) if (message.type !== "reply") store.receive(message as News);
  const { scene, routes, threats, suggestions, events, frame, problem } = store.state();
  expect(scene?.scenario.aircraft.map(({ kind }) => kind)).toEqual(["quadcopter", "wing"]);
  expect(threats[0]?.level).toBe("danger");
  expect(suggestions[0]?.id).toBe("a1");
  expect(suggestions[0]?.options[0]?.safe).toBe(true);
  expect(events[0]?.code).toBe("threat");
  expect(frame).toEqual(flight.at(-1));
  expect(routes.map(({ aircraft }) => aircraft)).toEqual(["a1", "a2"]);
  expect(problem).toBe("internal");
});

test("вибраний апарат лишається вибраним, доки він на сцені", () => {
  const { store } = opened();
  const scene = messages.find((message) => message.type === "scene");
  if (!scene) throw new Error("у зразках немає сцени");
  store.receive(scene);
  store.select("a2");
  store.receive({ ...scene, can_undo: true });
  expect(store.state().selected).toBe("a2");
  store.receive({ ...scene, scenario: { ...scene.scenario, aircraft: [] } });
  expect(store.state().selected).toBeNull();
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

test("помилку програми видно, доки не вдасться наступна команда", async () => {
  const { store, refused, ready } = opened();
  await ready;
  store.receive({ type: "problem", code: "internal" });
  refused.value = "not_flying";
  await store.send({ type: "pause" });
  expect(store.state().problem).toBe("internal");
  refused.value = null;
  await store.send({ type: "start" });
  expect(store.state().problem).toBeNull();
});

test("доки тягнуть повзунок, наступна перемотка чекає на попередню, а проміжні пропускаємо", async () => {
  const { store, sent, ready } = opened();
  await ready;
  await Promise.all([store.rewind(10), store.rewind(20), store.rewind(30)]);
  await store.rewind(5);
  expect(sent.slice(1).map((command) => command.type === "rewind" && command.time)).toEqual([10, 30, 5]);
});

test("програма іншої версії — це проблема, а не мовчання", () => {
  const store = new Store();
  store.receive({ type: "hello", contract: 999 });
  expect(store.state().problem).toBe("other_version");
});
