import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { type Command, type Demo, type News, play, type Recording, STEP_S } from "../link";
import { flight, messages } from "../link/samples";
import { unpacked } from "../scene/map/unpacked";
import { read } from "../site/flights";

const settings = { type: "settings", language: "uk", theme: "light", control: "act" } as const;
const FILES = import.meta.glob<string>("../site/flights/*.flight.gz", { query: "?url&inline", import: "default" });

async function recorded(demo: Demo): Promise<Recording> {
  const file = (await FILES[`../site/flights/${demo}.flight.gz`]?.()) as string;
  return read(demo, await unpacked(file), 1);
}

/** Програвач, у якого час іде лише тоді, коли скаже тест. */
async function opened(load: (demo?: Demo) => Promise<Recording>) {
  const news: News[] = [];
  const link = play((one) => news.push(one), { settings, load });
  expect((await link.send({ type: "open" })).refused).toBeNull();
  const last = () => news.findLast((one) => one.type === "frame");
  return { news, link, last, send: async (command: Command) => (await link.send(command)).refused };
}

const sample: Recording = {
  opening: [...messages.filter(({ type }) => type === "scene"), ...flight.slice(0, 1)],
  flight: flight.slice(1),
};
const steps = (count: number) => vi.advanceTimersByTime(count * STEP_S * 1000);

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

test("політ іде, стає на паузу й починається спочатку", async () => {
  const { send, last } = await opened(async () => sample);
  expect(last()).toMatchObject({ time: 0, state: "stopped" });
  steps(10);
  expect(last()?.time).toBe(0); // без «Старту» нічого не рухається
  await send({ type: "start" });
  steps(10);
  expect(last()?.state).toBe("flying");
  const { time } = last() as { time: number };
  expect(time).toBeGreaterThan(0);
  await send({ type: "pause" });
  steps(10);
  expect(last()).toMatchObject({ time, state: "paused" });
  await send({ type: "stop" });
  expect(last()).toMatchObject({ time: 0, state: "stopped" });
});

test("наприкінці політ стоїть, а «Старт» починає його знову", async () => {
  const { send, last } = await opened(async () => sample);
  await send({ type: "start" });
  steps(10_000);
  const end = last();
  expect(end).toMatchObject({ state: "paused", time: end?.till });
  await send({ type: "start" });
  steps(1);
  expect(last()?.time).toBeLessThan(1);
});

test("нічого, крім польоту й вигляду, змінити не можна", async () => {
  const { send, news } = await opened(async () => sample);
  const before = news.length;
  const changes: Command[] = [
    { type: "undo" },
    { type: "rewind", time: 3 },
    { type: "set_control", control: "advise" },
    { type: "remove", id: "drone" },
    { type: "new_scene" },
    { type: "add_aircraft", kind: "quadcopter", x: 0, y: 0 },
  ];
  for (const command of changes) expect(await send(command)).toBeNull();
  expect(news.length).toBe(before);
});

test("показуємо останній вибраний запис, хоч би котрий завантажився пізніше", async () => {
  const late = Promise.withResolvers<Recording>();
  const named = (demo: Demo): Recording => ({
    ...sample,
    opening: [{ type: "project", name: null, scene: 1, districts: [], demo }, ...sample.opening],
  });
  const { link, send, news } = await opened(async (demo) => (demo === "dense" ? late.promise : named("head_on")));
  const slow = link.send({ type: "open_demo", demo: "dense" });
  await send({ type: "open_demo", demo: "tower" });
  late.resolve(named("dense"));
  await slow;
  expect(news.flatMap((one) => (one.type === "project" ? [one.demo] : []))).toEqual(["head_on", "head_on"]);
});

test("запис не завантажився: кажемо про це, а попередній лишається", async () => {
  const quiet = vi.spyOn(console, "error").mockImplementation(() => undefined);
  const { send, last } = await opened(async (demo) => {
    if (demo) throw new Error("немає зв'язку");
    return sample;
  });
  expect(await send({ type: "open_demo", demo: "tower" })).toBe("cannot_read");
  await send({ type: "start" });
  steps(3);
  expect(last()?.time).toBeGreaterThan(0);
  quiet.mockRestore();
});

test("запізнілий запис не ховає біду останнього вибору", async () => {
  const quiet = vi.spyOn(console, "error").mockImplementation(() => undefined);
  const late = Promise.withResolvers<Recording>();
  const { link, send } = await opened(async (demo) => {
    if (demo === "tower") throw new Error("немає зв'язку");
    return demo === "dense" ? late.promise : sample;
  });
  const slow = link.send({ type: "open_demo", demo: "dense" });
  expect(await send({ type: "open_demo", demo: "tower" })).toBe("cannot_read");
  late.resolve(sample);
  expect((await slow).refused).toBe("cannot_read");
  quiet.mockRestore();
});

test.for(["head_on", "overtaking", "crossing", "dense", "tower"] as const)(
  "%s доходить до кінця, і до сторінки доходить кожне записане слово",
  async (demo) => {
    const recording = await recorded(demo);
    const { send, news } = await opened(async () => recording);
    await send({ type: "start" });
    steps(recording.flight.length);
    const bare = (one: object) => ({ ...one, state: null, since: null, till: null }); // це каже сам програвач
    const heard = news.filter(({ type }) => type !== "settings");
    const steady = [...recording.opening, ...recording.flight];
    const frames = heard.filter(({ type }) => type === "frame").map(bare);
    expect(frames.toSpliced(1, 1)).toEqual(steady.filter(({ type }) => type === "frame").map(bare)); // «Старт» показує той самий знімок ще раз
    expect(heard.filter(({ type }) => type !== "frame")).toEqual(steady.filter(({ type }) => type !== "frame"));
    expect(news.at(-1)).toMatchObject({ type: "frame", state: "paused" });
  },
);
