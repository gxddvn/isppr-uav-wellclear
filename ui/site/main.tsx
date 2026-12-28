// Прев'ю програми у звичайному браузері: записані польоти замість Python. Усе тримається лише в пам'яті сторінки,
// тому після перезавантаження вона знову така, як спочатку.

import { type Language, play } from "../link";
import { start } from "../start";
import { Store } from "../state";
import { flightOf } from "./flights";
import { Preview } from "./Preview";
import "./site.css";

const language: Language = /^uk\b/i.test(navigator.language) ? "uk" : "en";

await start(new Store({ watching: true }), <Preview />, (listener) =>
  play(listener, { settings: { type: "settings", language, theme: "light", control: "act" }, load: flightOf }),
);
