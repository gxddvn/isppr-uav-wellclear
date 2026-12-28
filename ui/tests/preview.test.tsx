import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import type { Demo, ProgramMessage } from "../link";
import { unpacked } from "../scene/map/unpacked";
import { read } from "../site/flights";
import { closestTo } from "../site/Numbers";
import { Preview } from "../site/Preview";
import { DEMOS, focusOf, type PageState, Store, StoreContext } from "../state";
import { apart, KMH, speak, text } from "../texts";

const FILES = import.meta.glob<string>("../site/flights/*.flight.gz", { query: "?url&inline", import: "default" });

/** Прев'ю в ту мить запису, яку вибрано. */
async function shown(demo: Demo, moment: (state: PageState) => boolean) {
  const { opening, flight } = read(
    demo,
    await unpacked((await FILES[`../site/flights/${demo}.flight.gz`]?.()) as string),
    1,
  );
  const store = new Store({ watching: true });
  const say = (message: ProgramMessage) => message.type !== "reply" && store.receive(message);
  opening.forEach(say);
  for (const message of flight) {
    if (moment(store.state())) break;
    say(message);
  }
  expect(moment(store.state())).toBe(true);
  const page = renderToStaticMarkup(
    <StoreContext value={store}>
      <Preview />
    </StoreContext>,
  );
  return { page, state: store.state() };
}

const advised = ({ suggestions }: PageState) => suggestions.some(({ act_at }) => act_at !== null);
const hints = (page: string) => [...page.matchAll(/<button[^>]*?title="([^"]*)"/g)].map(([, hint]) => hint);

test("кнопки лише такі, що нічого не міняють", async () => {
  speak("uk");
  const { page } = await shown("head_on", advised);
  const allowed = [
    "demos",
    "to_blue",
    "all_events",
    "look_whole",
    "look_follow",
    "look_north",
    "pause",
    "from_start",
    "collapse",
  ] as const;
  expect(hints(page).toSorted()).toEqual(allowed.map((one) => text(one)).toSorted());
  expect(page.match(/<button/g)).toHaveLength(allowed.length); // і кожна з підписом
  expect(page).not.toMatch(/<(input|select|textarea)/);
});

test("порада, відлік і чому — усе видно одразу", async () => {
  const { page } = await shown("head_on", advised);
  expect(page).toContain('class="stay"');
  expect(page).toContain(text("keep")); // що буде, якщо нічого не робити
  expect(page).toContain("countdown");
  expect(page).toMatch(/<details[^>]* open=""/);
  expect(page).not.toContain(text("decline"));
});

test("доки записаного польоту немає, екран не порожній", () => {
  const page = renderToStaticMarkup(
    <StoreContext value={new Store({ watching: true })}>
      <Preview />
    </StoreContext>,
  );
  expect(page).toContain("Omyn");
  expect(page).toContain("<progress");
});

test.for(DEMOS)("%s: на екрані ті самі числа, що й у програми", async (demo) => {
  speak("uk");
  const { page, state } = await shown(demo, advised);
  const words = page.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
  const focus = focusOf(state);
  const now = state.frame?.aircraft.find(({ id }) => id === focus?.id);
  const [threat] = state.threats;
  if (!now || !focus || !threat) throw new Error("про загрозу ще не сказано");
  expect(words).toContain(`Висота ${now.altitude.toFixed(0)} м`);
  expect(words).toContain(`Швидкість ${(now.speed * KMH).toFixed(0)} км/год`);
  expect(words).toContain(`Відстань ${apart(closestTo(state, focus)?.distance ?? 0).replace(/\s/g, " ")}`);
  expect(words).toContain(text(threat.level));
  expect(words).toContain(text(`demo_${demo}`));
});

test("відстань: до того, з ким загроза, а без неї — до найближчого апарата", () => {
  const at = (id: string, x: number, altitude = 100) => ({ id, x, y: 0, altitude });
  const frame = { aircraft: [at("a", 0), at("b", 300, 500), at("c", -900)] } as unknown as PageState["frame"];
  const threats = [{ one: "a", other: "c", now: { distance: 899 } }] as unknown as PageState["threats"];
  expect(closestTo({ frame, threats: [] }, { id: "a" })).toEqual({ id: "b", distance: 500 });
  expect(closestTo({ frame, threats }, { id: "a" })).toEqual({ id: "c", distance: 899 });
  expect(closestTo({ frame, threats }, { id: "c" })).toEqual({ id: "a", distance: 899 });
});
