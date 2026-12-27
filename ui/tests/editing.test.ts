import { Group } from "three";
import { expect, test, vi } from "vitest";
import type { Command, Frame, Scene } from "../link";
import { flight, messages } from "../link/samples";
import { Editing } from "../scene/editing";
import { type Eye, focal, groundUnder, middle, type Pixel, type Point, type Screen, standsAt } from "../scene/eye";
import type { Label } from "../scene/labels";
import { Store } from "../state";

const SCREEN: Screen = { width: 1280, height: 720, free: { left: 0, top: 0, right: 1280, bottom: 720 } };
const EYE: Eye = { x: 0, y: 0, distance: 1500, course: 0, pitch: 89.5 }; // майже згори: на екрані все, як на карті
const SCENE = messages.find(({ type }) => type === "scene") as Scene;
const STOPPED = { ...(flight[0] as Frame), state: "stopped" } as const;

/** Де точка на екрані, коли дивимося згори. */
function onScreen({ x, y, altitude }: Point): Pixel {
  const away = standsAt(EYE).altitude - altitude;
  const { x: across, y: down } = middle(SCREEN);
  return { x: across + (x / away) * focal(SCREEN), y: down - (y / away) * focal(SCREEN) };
}

async function opened(scenario: Partial<Scene["scenario"]> = {}) {
  const sent: Command[] = [];
  const store = new Store();
  const answer = { refused: null, least: null, most: null, created: "a9" };
  await store.open({
    send: (command) => {
      sent.push(command);
      return Promise.resolve({ type: "reply", number: sent.length, ...answer });
    },
  });
  const scene = { ...SCENE, scenario: { ...SCENE.scenario, ...scenario } };
  store.receive(scene);
  store.receive(STOPPED);
  await store.show("edit");
  const editing = new Editing(store, new Group(), new Group());
  const see = (cursor: Pixel | null = null) => editing.look({ eye: EYE, screen: SCREEN, cursor, onScreen });
  see();
  const draw = () => {
    const labels = new Map<string, Label>();
    const obstacles = editing.obstacles(scene.scenario.obstacles);
    editing.draw(editing.places(STOPPED.aircraft), obstacles, labels);
    return labels;
  };
  return { store, sent, editing, see, draw };
}

const [first] = STOPPED.aircraft;
const at = first as Point & { id: string; course: number };
const by = ({ x, y }: Pixel, dx: number, dy: number) => ({ x: x + dx, y: y + dy });

test("апарат їде за мишею, а програма дізнається про це один раз, коли відпустили", async () => {
  const { editing, sent, store } = await opened();
  const from = onScreen(at);
  const grip = editing.grab(from, at.id);
  sent.length = 0;
  for (const step of [20, 60, 100]) grip?.move(by(from, step, 0));
  const [moved] = editing.places(STOPPED.aircraft);
  expect(moved?.x).toBeGreaterThan(at.x + 50);
  expect(store.state().selected).toBe(at.id);
  expect(sent).toEqual([]);
  await grip?.drop();
  expect(sent).toEqual([{ type: "move_aircraft", id: at.id, x: moved?.x, y: moved?.y }]);
  expect(editing.places(STOPPED.aircraft)).toEqual(STOPPED.aircraft); // далі показуємо те, що сказала програма
});

test("Esc посеред руху лишає все, як було", async () => {
  const { editing, sent } = await opened();
  const from = onScreen(at);
  const grip = editing.grab(from, at.id);
  sent.length = 0;
  grip?.move(by(from, 90, 90));
  grip?.cancel();
  expect(editing.places(STOPPED.aircraft)).toEqual(STOPPED.aircraft);
  expect(sent).toEqual([]);
});

test("у польоті й поза редактором миша рухає карту, а не апарати", async () => {
  const { editing, store } = await opened();
  await store.show("fly");
  expect(editing.grab(onScreen(at), at.id)).toBeNull();
  await store.show("edit");
  store.receive({ ...STOPPED, state: "flying" });
  expect(editing.grab(onScreen(at), at.id)).toBeNull();
});

test("ручка над вибраним міняє висоту, а сам він лишається на місці", async () => {
  const { editing, sent, store, draw } = await opened();
  store.select(at.id);
  const handle = draw().get("handle height");
  const spot = by(onScreen(at), handle?.shift?.x ?? 0, handle?.shift?.y ?? 0);
  const grip = editing.grab(spot, null);
  sent.length = 0;
  grip?.move(by(spot, 0, -40));
  await grip?.drop();
  const [command] = sent;
  expect(command).toMatchObject({ type: "move_aircraft", id: at.id });
  expect(Object.keys(command ?? {}).sort()).toEqual(["altitude", "id", "type"]);
  expect((command as { altitude: number }).altitude).toBeGreaterThan(at.altitude);
});

test("апарат із маршрутом до старту не крутимо: він дивиться на першу точку", async () => {
  const [one] = SCENE.scenario.aircraft;
  if (!one) throw new Error("у зразках немає апаратів");
  const point = { x: 500, y: 500, altitude: 60, speed: null };
  for (const [route, turned] of [
    [[], true],
    [[point], false],
  ] as const) {
    const { store, draw } = await opened({ aircraft: [{ ...one, id: at.id, route }] });
    store.select(at.id);
    expect(draw().has("handle course")).toBe(turned);
  }
});

const ZONE = { id: "o1", kind: "zone", number: 1, x: 0, y: 0, bottom: 0, top: 100, radius: 200, name: null } as const;

test("велику зону спершу вибирають: доти під курсором карта", async () => {
  const { editing, store, sent, draw } = await opened({ aircraft: [], obstacles: [ZONE] });
  const middleOf = onScreen({ x: 0, y: 0, altitude: 0 });
  expect(editing.grab(middleOf, "o1")).toBeNull();
  store.select("o1");
  draw();
  const grip = editing.grab(middleOf, "o1");
  sent.length = 0;
  grip?.move(by(middleOf, 0, 100));
  await grip?.drop();
  expect(sent).toEqual([{ type: "change_obstacle", id: "o1", x: 0, y: expect.any(Number) }]);
});

test("край зони тягнуть до потрібного радіуса", async () => {
  const { editing, store, sent, draw } = await opened({ obstacles: [ZONE] });
  store.select("o1");
  const edge = onScreen(draw().get("handle size")?.at as Point);
  const grip = editing.grab(edge, "o1");
  sent.length = 0;
  grip?.move(onScreen({ x: 350, y: 0, altitude: 0 }));
  await grip?.drop();
  expect(sent).toEqual([{ type: "change_obstacle", id: "o1", radius: 350 }]);
});

test("те, що несуть зі списку, видно під курсором, а ставлять там, де відпустили", async () => {
  const { editing, store, sent, see } = await opened();
  store.carry("tower", true);
  const cursor = { x: 700, y: 300 };
  see(cursor);
  const [ghost] = editing.obstacles([]);
  const under = groundUnder(cursor, EYE, SCREEN);
  expect([ghost?.x, ghost?.y]).toEqual([under?.x, under?.y]);
  expect(editing.put(cursor)).toBe(true);
  expect(sent.at(-1)).toEqual({ type: "add_obstacle", kind: "tower", x: under?.x, y: under?.y });
  expect(store.state().carried).toBeNull();
  expect(editing.put(cursor)).toBe(false); // руки вже порожні
});

test("новий апарат під курсором уже на своїй висоті, тому після відпускання не стрибає", async () => {
  const { editing, store, see } = await opened();
  store.carry("plane");
  const cursor = { x: 900, y: 200 };
  see(cursor);
  expect(editing.places([])).toMatchObject([groundUnder(cursor, EYE, SCREEN, 300)]);
  expect(editing.aircraft([]).map(({ kind }) => kind)).toEqual(["plane"]);
});

const POINTS = [
  { x: 300, y: 0, altitude: 60, speed: null },
  { x: 300, y: 400, altitude: 80, speed: 8 },
] as const;

async function withRoute() {
  const [one] = SCENE.scenario.aircraft;
  if (!one) throw new Error("у зразках немає апаратів");
  const all = await opened({ aircraft: [{ ...one, id: at.id, route: POINTS }], obstacles: [] });
  all.store.receive({ type: "routes", routes: [] }); // шлях іще не прийшов: середина відрізка — на прямій
  all.store.select(at.id);
  all.draw();
  all.sent.length = 0;
  return all;
}

function routeIn([command]: readonly Command[]): readonly Point[] {
  if (command?.type !== "set_route") throw new Error("маршруту не надіслано");
  return command.route;
}

test("точку маршруту пересувають, а решта маршруту лишається", async () => {
  const { editing, sent, store } = await withRoute();
  const from = onScreen(POINTS[0]);
  const grip = editing.grab(from, null);
  grip?.move(by(from, 60, 0));
  expect(store.state().point).toBe(1);
  expect(sent).toEqual([]);
  await grip?.drop();
  expect(sent).toMatchObject([{ type: "set_route", id: at.id, route: [{ y: 0, altitude: 60 }, POINTS[1]] }]);
  expect(routeIn(sent)[0]?.x).toBeGreaterThan(330);
});

test("за середину відрізка тягнуть нову точку", async () => {
  const { editing, sent } = await withRoute();
  const from = onScreen({ x: 300, y: 200, altitude: 70 });
  const grip = editing.grab(from, null);
  grip?.move(by(from, 50, 0));
  await grip?.drop();
  expect(routeIn(sent)).toMatchObject([POINTS[0], { altitude: 70, speed: null }, POINTS[1]]);
});

test("ручка над вибраною точкою міняє лише її висоту", async () => {
  const { editing, sent, store, draw } = await withRoute();
  store.select(at.id, 2);
  const shift = draw().get("handle height")?.shift;
  const spot = by(onScreen(POINTS[1]), shift?.x ?? 0, shift?.y ?? 0);
  const grip = editing.grab(spot, null);
  grip?.move(by(spot, 0, -30));
  await grip?.drop();
  const route = routeIn(sent);
  expect(route[0]).toEqual(POINTS[0]);
  expect(route[1]).toMatchObject({ x: 300, y: 400, speed: 8 });
  expect(route[1]?.altitude).toBeGreaterThan(80);
});

test("доки ставлять точки, клік додає їх у кінець, а клік по точці вибирає її", async () => {
  const { editing, sent, store } = await withRoute();
  const free = onScreen({ x: -200, y: -200, altitude: 80 });
  expect(editing.click(free)).toBe(false); // точок ще не ставлять: клік знімає вибір
  store.addPoints(true);
  expect(editing.click(free)).toBe(true);
  await vi.waitFor(() => expect(sent).toHaveLength(1));
  const route = routeIn(sent);
  expect(route).toMatchObject([...POINTS, { x: -200, y: -200, altitude: 80, speed: null }]);
  expect(editing.click(onScreen(POINTS[0]))).toBe(true);
  expect(store.state().point).toBe(1);
});
