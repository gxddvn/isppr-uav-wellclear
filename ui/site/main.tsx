// Прев'ю програми у звичайному браузері: записані польоти замість Python. Усе тримається лише в пам'яті сторінки.

import { type Language, play } from "../link";
import { Decision } from "../panels/decision/Decision";
import { Panels } from "../panels/Panels";
import { Scene } from "../scene";
import { start } from "../start";
import { Store } from "../state";
import { flightOf } from "./flights";
import "./site.css";

const language: Language = /^uk\b/i.test(navigator.language) ? "uk" : "en";

await start(
  new Store(),
  <>
    <Scene />
    <Panels>
      <Decision />
    </Panels>
  </>,
  (listener) =>
    play(listener, { settings: { type: "settings", language, theme: "light", control: "act" }, load: flightOf }),
);
