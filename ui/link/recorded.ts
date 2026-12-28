// П'ять секунд польоту зі зразків: щоб робити вигляд сторінки у звичайному браузері, npm run dev.

import type { SettingsNow } from "./contract";
import type { Link, Listener } from "./link";
import { play } from "./player";
import { flight, messages } from "./samples";

const OPENING = ["hello", "cities", "project", "scene", "routes"];

export function connectToRecorded(listener: Listener): Promise<Link> {
  const settings = messages.find(({ type }) => type === "settings") as SettingsNow;
  const opening = [...messages.filter(({ type }) => OPENING.includes(type)), ...flight.slice(0, 1)];
  return Promise.resolve(play(listener, { settings, load: async () => ({ opening, flight: flight.slice(1) }) }));
}
