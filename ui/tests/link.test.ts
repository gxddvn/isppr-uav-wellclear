import { expect, test } from "vitest";
import type { PageMessage } from "../link/contract";
import { Conversation, type News } from "../link/link";
import { commands, flight, messages } from "../link/samples";

function talk() {
  const posted: PageMessage[] = [];
  const news: News[] = [];
  const conversation = new Conversation(
    (message) => posted.push(message),
    (one) => news.push(one),
  );
  return { conversation, posted, news };
}

test("команди виглядають так само, як їх читає Python", () => {
  const { conversation, posted } = talk();
  for (const { command } of commands) void conversation.send(command);
  expect(posted).toEqual(commands);
});

test("кожна команда отримує саме свою відповідь", async () => {
  const { conversation, news } = talk();
  const first = conversation.send({ type: "pause" });
  const second = conversation.send({ type: "start" });
  const nothing = { least: null, most: null, created: null };
  conversation.receive({ type: "reply", number: 2, refused: null, ...nothing });
  conversation.receive({ type: "reply", number: 1, refused: "not_flying", ...nothing });
  expect((await first).refused).toBe("not_flying");
  expect((await second).refused).toBeNull();
  expect(news).toEqual([]);
});

test("решта повідомлень — новини", () => {
  const { conversation, news } = talk();
  const sent = [...messages, ...flight.slice(0, 2)];
  for (const message of sent) conversation.receive(message);
  expect(news).toEqual(sent.filter(({ type }) => type !== "reply"));
});
