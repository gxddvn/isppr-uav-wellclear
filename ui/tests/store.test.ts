import { expect, test } from "vitest";
import type { Command, News, Reply } from "../link";
import { flight, messages } from "../link/samples";
import { Store, trouble } from "../state/store";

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
  store.receive({ type: "hello", version: "9.0.0", contract: 999 });
  expect(store.state().problem).toBe("other_version");
});

/** Програма, яка на команди відповідає за списком: чому відмовлено й що створено. */
async function answering(...answers: { refused?: Reply["refused"]; created?: string }[]) {
  const store = new Store();
  const sent: Command[] = [];
  const nothing = { refused: null, least: null, most: null, created: null };
  await store.open({
    send(command) {
      const answer = sent.length ? answers[sent.length - 1] : {}; // перша команда — open
      sent.push(command);
      return Promise.resolve({ type: "reply", number: sent.length, ...nothing, ...answer });
    },
  });
  return { store, sent, after: () => sent.slice(1) };
}

test("3D-графіки немає — людина знає чому, хоч би що натискала", async () => {
  const { store, ready } = opened();
  await ready;
  store.cannotDraw();
  await store.send({ type: "start" });
  expect(store.state().problem).toBe("no_graphics");
});

test("без 3D-графіки видно й чому не вдалася команда", async () => {
  const { store, refused, ready } = opened();
  await ready;
  store.cannotDraw();
  expect(trouble(store.state())).toBe("no_graphics");
  refused.value = "not_flying";
  await store.send({ type: "pause" });
  expect(trouble(store.state())).toBe("not_flying");
  refused.value = null;
  await store.send({ type: "start" });
  expect(trouble(store.state())).toBe("no_graphics");
});

test("незбережене: зберегти й піти далі", async () => {
  const { store, after } = await answering({ refused: "unsaved" });
  await store.leave({ type: "new_scene" });
  expect(store.state().asking).toEqual({ type: "new_scene" });
  expect(store.state().refused).toBeNull(); // замість напису про відмову — питання
  await store.answer(true);
  expect(after()).toEqual([{ type: "new_scene" }, { type: "save_file" }, { type: "new_scene" }]);
  expect(store.state().asking).toBeNull();
});

test("незбережене: передумали вибирати файл — сцена лишається", async () => {
  const { store, after } = await answering({ refused: "unsaved" }, { refused: "not_chosen" });
  await store.leave({ type: "open_file" });
  await store.answer(true);
  expect(after()).toEqual([{ type: "open_file" }, { type: "save_file" }]);
  expect(store.state().refused).toBeNull();
});

test("незбережене: не зберігати або нічого не робити", async () => {
  const { store, after } = await answering();
  store.receive({ type: "leaving" }); // людина закриває вікно
  await store.answer(null);
  expect(after()).toEqual([]);
  store.receive({ type: "leaving" });
  await store.answer(false);
  expect(after()).toEqual([{ type: "leave", lose: true }]);
});

test("порожня сцена відкривається в редакторі, готова — в польоті, а правки режиму не міняють", () => {
  const { store } = opened();
  const scene = messages.find((message) => message.type === "scene");
  if (!scene) throw new Error("у зразках немає сцени");
  const empty = { ...scene, scenario: { ...scene.scenario, aircraft: [], obstacles: [] } };
  const project = (number: number) =>
    ({ type: "project", name: null, scene: number, districts: [], demo: null }) as const;
  store.receive(project(1));
  store.receive(empty);
  expect(store.state().mode).toBe("edit");
  store.receive(scene);
  expect(store.state().mode).toBe("edit");
  store.select("a1");
  store.receive(project(2));
  store.receive(scene);
  expect(store.state()).toMatchObject({ mode: "fly", selected: null });
});

test("редактор зупиняє політ, а старт повертає з редактора", async () => {
  const { store, sent, ready } = opened();
  await ready;
  const frame = flight.at(-1);
  if (!frame) throw new Error("у зразках немає знімків");
  store.receive({ ...frame, state: "flying" });
  await store.show("edit");
  expect(sent.at(-1)).toEqual({ type: "pause" });
  store.receive({ ...frame, state: "paused" });
  expect(store.state().mode).toBe("edit");
  store.receive({ ...frame, state: "flying" });
  expect(store.state().mode).toBe("fly");
});

test("щойно поставлене й копія стають вибраними", async () => {
  const { store } = await answering({ created: "a7" }, { created: "a8" });
  store.carry("fpv", true);
  await store.put("fpv", { x: 1, y: 2 });
  expect(store.state()).toMatchObject({ carried: null, selected: "a7" });
  await store.copy("a7");
  expect(store.state().selected).toBe("a8");
});

test("точки маршруту додають, міняють і прибирають, а вибір іде за ними", async () => {
  const { store, after } = await answering();
  const scene = messages.find((message) => message.type === "scene");
  const aircraft = scene?.scenario.aircraft.find(({ route }) => route.length);
  if (!scene || !aircraft) throw new Error("у зразках немає маршруту");
  store.receive(scene);
  store.select(aircraft.id);
  store.addPoints(true);
  await store.addPoint({ x: 10.4, y: 20.6 });
  const { route, start, id } = aircraft;
  const altitude = route.at(-1)?.altitude;
  const added = { x: 10, y: 21, altitude, speed: null };
  expect(after()).toEqual([{ type: "set_route", id, route: [...route, added] }]);
  expect(store.state()).toMatchObject({ point: route.length + 1, adding: true });
  await store.changePoint(1, { altitude: 90 });
  expect(after().at(-1)).toMatchObject({
    type: "set_route",
    route: [{ altitude: 90, x: route[0]?.x }, ...route.slice(1)],
  });
  await store.changePoint(0, { altitude: start.altitude + 5 }); // старт пересувають разом з апаратом
  expect(after().at(-1)).toEqual({ type: "move_aircraft", id, altitude: start.altitude + 5 });
  await store.removePoint(1);
  expect(after().at(-1)).toEqual({ type: "set_route", id, route: route.slice(1) });
  expect(store.state().point).toBe(0);
  store.select(null);
  expect(store.state().adding).toBe(false);
});

test("швидкі правки маршруту не стирають одна одну", async () => {
  const scene = messages.find((message) => message.type === "scene");
  const one = scene?.scenario.aircraft.find(({ route }) => route.length > 1);
  if (!scene || !one) throw new Error("у зразках немає маршруту");
  const store = new Store();
  let { route } = one;
  const nothing = { refused: null, least: null, most: null, created: null };
  await store.open({
    async send(command) {
      await new Promise((answer) => setTimeout(answer, 5)); // програма відповідає не одразу
      if (command.type === "set_route") {
        route = command.route;
        const aircraft = scene.scenario.aircraft.map((other) => (other.id === one.id ? { ...other, route } : other));
        store.receive({ ...scene, scenario: { ...scene.scenario, aircraft } });
      }
      return { type: "reply", number: 1, ...nothing };
    },
  });
  store.receive(scene);
  const before = route;
  store.select(one.id);
  await Promise.all([10, 20, 30].map((x) => store.addPoint({ x, y: 0 })));
  expect(route.map(({ x }) => x)).toEqual([...before.map(({ x }) => x), 10, 20, 30]);
  await Promise.all([store.changePoint(1, { altitude: 95 }), store.addPoint({ x: 40, y: 0 })]);
  expect([route[0]?.altitude, route.at(-1)?.x]).toEqual([95, 40]);
  const { length } = route;
  await Promise.all([store.removePoint(1), store.removePoint(1)]); // Delete двічі: друга точка лишається
  expect(route).toHaveLength(length - 1);
});

test("завантажене місто відкривається само, лише поки людина його вибирає", async () => {
  const { store, after } = await answering();
  const scene = messages.find((message) => message.type === "scene");
  const loading = messages.find((message) => message.type === "download");
  if (!scene || loading?.type !== "download") throw new Error("у зразках немає завантаження");
  const loaded = { ...loading, stage: null };
  const opening = { type: "new_scene", city: loading.id };
  store.receive(scene);
  store.receive(loading);
  store.receive(loaded);
  expect(after()).toEqual([]); // список закрито: людина вже робить щось інше, тож лише кажемо
  expect(store.state().download).toEqual(loaded);

  store.showCities(true);
  store.download(loading.id);
  store.showCities(false);
  store.showCities(true); // тепер шукають уже інше місто
  store.receive(loaded);
  expect(after()).toMatchObject([{ type: "download_city" }]);
  expect(store.state()).toMatchObject({ download: loaded, citiesOpen: true });

  store.download(loading.id);
  store.receive(loading);
  store.receive(loaded);
  expect(after().slice(1)).toMatchObject([{ type: "download_city" }, opening]);
  expect(store.state()).toMatchObject({ download: null, citiesOpen: false });

  store.receive({ ...loaded, problem: "no_internet" });
  expect(store.state().download?.problem).toBe("no_internet");
  expect(after()).toHaveLength(3);
});
