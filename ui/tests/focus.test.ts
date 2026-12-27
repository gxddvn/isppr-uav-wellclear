import { expect, test } from "vitest";
import type { Event, News, Suggestion, Threat } from "../link";
import { flight, messages } from "../link/samples";
import { concernOf, focusOf, maneuverOf } from "../state/focus";
import { Store } from "../state/store";

/** Два апарати, a1 і a2, з цими загрозами, порадами й подіями. */
function state({ threats = [], suggestions = [], events = [], selected = null }: Partial<ReturnType<Store["state"]>>) {
  const store = new Store();
  for (const message of [...messages, ...flight]) if (message.type !== "reply") store.receive(message as News);
  store.receive({ type: "threats", threats, risk: 0 });
  store.receive({ type: "suggestions", suggestions });
  store.receive({ type: "events", events });
  store.select(selected);
  return store.state();
}

const threat = (one: string, other: string) => ({ one, other }) as Threat;
const suggestion = (id: string) => ({ id }) as Suggestion;
const event = (one: string, code: Event["code"], time: number): Event => ({
  ...{ time, code, one },
  ...{ other: null, level: null, maneuver: { action: "climb", amount: 20 }, by: "operator" },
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

test("апарат маневрує, доки не повернувся на маршрут", () => {
  const [begun, other, back] = [event("a1", "maneuver", 1), event("a2", "maneuver", 2), event("a1", "return", 3)];
  expect(maneuverOf(state({ events: [begun, other] }), "a1")).toEqual(begun);
  expect(maneuverOf(state({ events: [begun, other, back] }), "a1")).toBeNull();
  expect(maneuverOf(state({}), "a1")).toBeNull();
});
