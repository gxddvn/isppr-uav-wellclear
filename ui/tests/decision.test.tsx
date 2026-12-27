import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { Options } from "../panels/decision/Options";
import { Why } from "../panels/decision/Why";
import type { Option, Suggestion, Threat } from "../state";
import { text } from "../texts";

const option = (action: Option["maneuver"]["action"], safe = true): Option => ({
  ...{ maneuver: { action, amount: 20, speed: null }, score: 1, safe, other: null },
  closest: { distance: 700, horizontal: 700, vertical: 0 },
});
const suggestion = (actions: Option["maneuver"]["action"][], act_at: number | null = null) =>
  ({ id: "a1", criterion: "wald", options: actions.map((one) => option(one)), act_at }) as unknown as Suggestion;
const drawn = (given: Suggestion) => renderToStaticMarkup(<Options suggestion={given} time={10} />);
const buttons = (page: string) => [...page.matchAll(/<button.*?<\/button>/g)].map(([one]) => one);

test("перша — порада програми, решта завжди в тому самому порядку", () => {
  const order = (actions: Option["maneuver"]["action"][]) =>
    buttons(drawn(suggestion(actions))).map((one) => /<span>(.*?)<\/span>/.exec(one)?.[1]);
  const one = order(["climb", "hover", "keep", "left", "right"]);
  expect(one).toEqual(order(["climb", "right", "left", "hover", "keep"]));
  expect(one).toHaveLength(5); // порада, три інші маневри й відмова
  expect(one.at(-1)).toBe(text("decline"));
});

test("радимо летіти як зараз: приймати нічого, і відлік не йде", () => {
  const page = drawn(suggestion(["keep", "climb"], 15));
  expect(page).toContain(text("keep"));
  expect(page).not.toContain("countdown");
  expect(buttons(page)).toHaveLength(1);
  expect(drawn(suggestion(["climb", "keep"], 15))).toContain("countdown");
});

test("чому небезпечно: порушення попереду, уже сталося або його не буде", () => {
  const reason = (violation_in: number | null, value: number) =>
    renderToStaticMarkup(
      <Why
        threat={{ risk: 0.5, violation_in, reasons: [{ code: "time", value, share: 1 }] } as unknown as Threat}
        suggestion={undefined}
      />,
    );
  expect(reason(0, 0)).toContain(text("reason_violated"));
  expect(reason(0.4, 0.4)).toContain(text("reason_violation", { value: "1" }));
  expect(reason(null, 40)).toContain(text("reason_time", { value: "40" }));
});

test("коли маневр обрано за правилами польотів, про це сказано", () => {
  const threat = { risk: 0.5, violation_in: 30, reasons: [] } as unknown as Threat;
  const why = (rule: Suggestion["rule"]) =>
    renderToStaticMarkup(<Why threat={threat} suggestion={{ criterion: "wald", rule }} />);
  expect(why("head_on")).toContain(text("rule_head_on"));
  expect(why(null)).not.toContain(text("rule_head_on"));
});
