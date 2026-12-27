import { expect, test } from "vitest";
import type { Event, News, Suggestion, Threat } from "../link";
import { flight, messages } from "../link/samples";
import { concernOf, declinedOf, focusOf, maneuverOf } from "../state/focus";
import { type PageState, Store } from "../state/store";

/** Два апарати, a1 і a2, з цими загрозами, порадами й подіями. */
function state({
  threats = [],
  suggestions = [],
  events = [],
  selected = null,
  held = null,
}: Partial<ReturnType<Store["state"]>>) {
  const store = new Store();
  for (const message of [...messages, ...flight]) if (message.type !== "reply") store.receive(message as News);
  store.receive({ type: "threats", threats, risk: 0 });
  store.receive({ type: "suggestions", suggestions });
  store.receive({ type: "events", events });
  store.select(selected);
  store.hold(held);
  return store.state();
}

const threat = (one: string, other: string) => ({ one, other }) as Threat;
const suggestion = (id: string) => ({ id }) as Suggestion;
const event = (one: string, code: Event["code"], time: number): Event => ({
  ...{ time, code, one },
  ...{ other: null, level: null, maneuver: { action: "climb", amount: 20, speed: null }, by: "operator" },
});

test("доки спокійно, рішення нікому не потрібне, а профіль показує перший дрон", () => {
  expect(concernOf(state({ selected: "a2" }))).toBeNull();
  expect(focusOf(state({}))?.id).toBe("a1");
  expect(focusOf(state({ selected: "a2" }))?.id).toBe("a2");
});

test("панель показує того, кому загрожує, навіть коли вибрано іншого", () => {
  const near = { threats: [threat("a2", "o3")], suggestions: [suggestion("a2")] };
  expect(concernOf(state({ ...near, selected: "a1" }))?.id).toBe("a2");
  expect(focusOf(state({ ...near, selected: "a1" }))?.id).toBe("a1");
  expect(focusOf(state(near))?.id).toBe("a2");
});

test("коли загрожує обом, вирішуємо за вибраного", () => {
  const near = { threats: [threat("a1", "a2")], suggestions: [suggestion("a1"), suggestion("a2")] };
  expect(concernOf(state({ ...near, selected: "a2" }))?.id).toBe("a2");
  expect(concernOf(state(near))?.id).toBe("a1");
  expect(concernOf(state({ threats: [threat("a1", "a2")], suggestions: [suggestion("a2")] }))?.id).toBe("a2");
});

/** Та сама сцена, але a2 — літак. */
function withPlane(part: Partial<PageState>): PageState {
  const now = state(part);
  if (!now.scene) throw new Error("у зразках немає сцени");
  const { scenario } = now.scene;
  const aircraft = scenario.aircraft.map((one) => (one.id === "a2" ? { ...one, kind: "plane" as const } : one));
  return { ...now, scene: { ...now.scene, scenario: { ...scenario, aircraft } } };
}

test("вибрали літак, що загрожує дронові: порада дронові лишається на панелі", () => {
  const near = { threats: [threat("a1", "a2")], selected: "a2" };
  expect(concernOf(withPlane({ ...near, suggestions: [suggestion("a1")] }))?.id).toBe("a1");
  expect(concernOf(withPlane(near))?.id).toBe("a1"); // пораду ще рахують
  expect(focusOf(withPlane(near))?.id).toBe("a2"); // а профіль показує, кого вибрано
});

test("доки пораду читають, панель не перескакує на терміновішого", () => {
  const near = { threats: [threat("a2", "o3"), threat("a1", "o3")], suggestions: [suggestion("a1"), suggestion("a2")] };
  expect(concernOf(state(near))?.id).toBe("a2");
  expect(concernOf(state({ ...near, held: "a1" }))?.id).toBe("a1");
  expect(concernOf(state({ ...near, held: "a1", suggestions: [suggestion("a2")] }))?.id).toBe("a2");
  expect(concernOf(state({ ...near, held: "a1", selected: "a2" }))?.id).toBe("a2");
});

test("пораду відхилено, доки загроза не зросла", () => {
  const [no, other, more] = [event("a1", "decline", 2), event("a2", "clear", 3), event("a1", "threat", 4)];
  expect(declinedOf(state({ events: [event("a1", "threat", 1), no, other] }), "a1")).toBe(true);
  expect(declinedOf(state({ events: [no, more] }), "a1")).toBe(false);
  expect(declinedOf(state({ events: [no] }), "a2")).toBe(false);
});

test("апарат маневрує, доки не повернувся на маршрут", () => {
  const [begun, other, back] = [event("a1", "maneuver", 1), event("a2", "maneuver", 2), event("a1", "return", 3)];
  expect(maneuverOf(state({ events: [begun, other] }), "a1")).toEqual(begun);
  expect(maneuverOf(state({ events: [begun, other, back] }), "a1")).toBeNull();
  expect(maneuverOf(state({}), "a1")).toBeNull();
});
