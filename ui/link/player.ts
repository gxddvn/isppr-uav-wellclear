// Записаний політ замість програми: ним живе сторінка-прев'ю, а під час npm run dev — і сторінка самої програми.
// Уміє старт, паузу, спочатку, інший запис і вигляд. Решту команд мовчки пропускає: правити сцену нема кому.

import {
  type Command,
  type Demo,
  type Frame,
  type ProgramMessage,
  type Reply,
  type SettingsNow,
  STEP_S,
  type State,
} from "./contract";
import { Conversation, type Link, type Listener } from "./link";

export interface Recording {
  readonly opening: readonly ProgramMessage[]; // сцена перед стартом, останній — її знімок
  readonly flight: readonly ProgramMessage[]; // усе, що було далі. Кожен крок політ закінчує знімком
}

interface Options {
  readonly settings: SettingsNow;
  /** Де взяти запис. Без назви — той, що відкривається першим. */
  readonly load: (demo?: Demo) => Promise<Recording>;
}

const isFrame = (message: ProgramMessage | undefined): message is Frame => message?.type === "frame";

export function play(listener: Listener, { settings, load }: Options): Link {
  let look = settings;
  let recording: Recording = { opening: [], flight: [] };
  let next = 0; // з якого повідомлення почнеться наступний крок
  let frame: Frame | null = null;
  let state: State = "stopped";
  let clock: ReturnType<typeof setInterval> | undefined;
  let asked = 0; // скільки записів просили: показуємо лише останній
  let latest: Promise<Reply["refused"]> = Promise.resolve(null); // чим скінчилося останнє прохання

  /** Знімок з теперішнім станом. Записано весь політ, тож його кінець відомо з самого початку. */
  const show = () => {
    const end = recording.flight.at(-1);
    if (frame) conversation.receive({ ...frame, state, since: 0, till: isFrame(end) ? end.time : frame.time });
  };
  const turn = (now: State) => {
    state = now;
    clearInterval(clock);
    if (now === "flying") clock = setInterval(step, STEP_S * 1000);
  };
  const say = (message: ProgramMessage) => {
    if (isFrame(message)) frame = message;
    else conversation.receive(message);
  };
  const begin = () => {
    turn("stopped");
    next = 0;
    recording.opening.forEach(say);
  };
  const step = () => {
    while (next < recording.flight.length) {
      const message = recording.flight[next++] as ProgramMessage;
      say(message);
      if (isFrame(message)) break;
    }
    if (next >= recording.flight.length) turn("paused");
    show();
  };
  const open = (demo?: Demo): Promise<Reply["refused"]> => {
    latest = bring(demo, ++asked);
    return latest;
  };
  const bring = async (demo: Demo | undefined, number: number): Promise<Reply["refused"]> => {
    try {
      const loaded = await load(demo);
      if (number !== asked) return latest; // поки вантажили, вибрали інший
      recording = loaded;
    } catch (error) {
      console.error(error);
      return number === asked ? "cannot_read" : latest;
    }
    begin();
    show();
    return null;
  };

  const execute = async (command: Command): Promise<Reply["refused"]> => {
    switch (command.type) {
      case "open":
        conversation.receive(look);
        return open();
      case "open_demo":
        return open(command.demo);
      case "change_settings":
        look = {
          type: "settings",
          language: command.language ?? look.language,
          theme: command.theme ?? look.theme,
          control: command.control ?? look.control,
        };
        conversation.receive(look);
        return null;
      case "start":
        if (state === "flying") return "already_flying";
        if (next >= recording.flight.length) begin(); // додивилися до кінця: тепер спочатку
        turn("flying");
        break;
      case "pause":
        if (state !== "flying") return "not_flying";
        turn("paused");
        break;
      case "stop":
        begin();
        break;
      default:
        return null;
    }
    show();
    return null;
  };

  const conversation = new Conversation(({ number, command }) => {
    execute(command).then((refused) =>
      conversation.receive({ type: "reply", number, refused, least: null, most: null, created: null }),
    );
  }, listener);
  return conversation;
}
