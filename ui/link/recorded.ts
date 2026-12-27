// Записаний політ замість програми: щоб робити вигляд сторінки у звичайному браузері, npm run dev.

import { type Command, type Frame, type PageMessage, type Refusal, STEP_S, type State } from "./contract";
import { Conversation, type Link, type Listener } from "./link";
import { flight, messages } from "./samples";

export function connectToRecorded(listener: Listener): Promise<Link> {
  let moment = 0;
  let state: State = "stopped";

  const news = (type: "hello" | "scene") => {
    for (const message of messages) if (message.type === type) conversation.receive(message);
  };
  const frame = () => {
    const recorded = flight[moment] as Frame;
    conversation.receive({ ...recorded, state });
  };

  const execute = (command: Command): Refusal | null => {
    switch (command.type) {
      case "open":
        news("hello");
        news("scene");
        break;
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
      case "mark":
        conversation.receive({ type: "marked", aircraft: command.aircraft, time: (flight[moment] as Frame).time });
        return null;
    }
    frame();
    return null;
  };

  const conversation = new Conversation(({ number, command }: PageMessage) => {
    const refused = execute(command);
    queueMicrotask(() => conversation.receive({ type: "reply", number, refused }));
  }, listener);

  setInterval(() => {
    if (state !== "flying") return;
    moment = (moment + 1) % flight.length;
    frame();
  }, STEP_S * 1000);
  return Promise.resolve(conversation);
}
