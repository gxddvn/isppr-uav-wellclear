import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import type { Demo, ProgramMessage } from "../link";
import { unpacked } from "../scene/map/unpacked";
import { read } from "../site/flights";
import { Preview } from "../site/Preview";
import { type PageState, Store, StoreContext } from "../state";
import { speak, text } from "../texts";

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
