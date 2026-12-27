// Записаний політ замість програми: щоб робити вигляд сторінки у звичайному браузері, npm run dev.
// Уміє лише старт, паузу, стоп і налаштування: правити сцену без програми нема кому.

import {
  type Command,
  type Frame,
  type PageMessage,
  type Refusal,
  type SettingsNow,
  STEP_S,
  type State,
} from "./contract";
import { Conversation, type Link, type Listener } from "./link";
import { flight, messages } from "./samples";

export function connectToRecorded(listener: Listener): Promise<Link> {
  let moment = 0;
  let state: State = "stopped";
  let settings = messages.find(({ type }) => type === "settings") as SettingsNow;

  const everything = () => {
    for (const message of messages)
      if (["hello", "settings", "cities", "project", "scene", "routes"].includes(message.type))
        conversation.receive(message);
  };
  const frame = () => {
    const recorded = flight[moment] as Frame;
    conversation.receive({ ...recorded, state });
  };

  const execute = (command: Command): Refusal | null => {
    switch (command.type) {
      case "open":
        everything();
        break;
      case "change_settings":
        settings = {
          type: "settings",
          language: command.language ?? settings.language,
          theme: command.theme ?? settings.theme,
          control: command.control ?? settings.control,
        };
        conversation.receive(settings);
        return null;
      case "start":
        if (state === "flying") return "already_flying";
        state = "flying";
        break;
      case "pause":
        if (state !== "flying") return "not_flying";
        state = "paused";
        break;
      case "stop":
        state = "stopped";
        moment = 0;
        break;
    }
    frame();
    return null;
  };

  const conversation = new Conversation(({ number, command }: PageMessage) => {
    const refused = execute(command);
    const reply = { type: "reply", number, refused, least: null, most: null, created: null } as const;
    queueMicrotask(() => conversation.receive(reply));
  }, listener);

  setInterval(() => {
    if (state !== "flying") return;
    moment = (moment + 1) % flight.length;
    frame();
  }, STEP_S * 1000);
  return Promise.resolve(conversation);
}
