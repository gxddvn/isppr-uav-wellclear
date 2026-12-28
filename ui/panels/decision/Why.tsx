import type { Suggestion, Threat } from "../../state";
import { KMH, text } from "../../texts";

interface WhyProps {
  readonly threat: Threat;
  readonly suggestion: Pick<Suggestion, "criterion" | "rule"> | undefined;
  readonly open?: boolean; // показати одразу все
}

/** Чому це небезпечно і як вибрано маневр. Складові — від найважливішої, головну видно одразу. */
export function Why({ threat: { risk, reasons, violation_in }, suggestion, open = false }: WhyProps) {
  const [main, ...rest] = reasons.map(({ code, value }) =>
    text(code === "time" ? timeReason(violation_in) : `reason_${code}`, {
      value: code === "time" ? `${Math.ceil(value)}` : Math.abs(code === "closing" ? value * KMH : value).toFixed(0),
    }),
  );
  return (
    <details className="why" open={open}>
      <summary>{text("why", { reason: main ?? "" })}</summary>
      <p>{[text("risk", { value: (risk * 100).toFixed(0) }), ...rest].join(", ")}.</p>
      {suggestion && <p>{text(suggestion.criterion)}</p>}
      {suggestion?.rule && <p>{text(`rule_${suggestion.rule}`)}</p>}
    </details>
  );
}

/** Час рахуємо до порушення, а якщо його не буде — до найближчої точки. */
function timeReason(violation: Threat["violation_in"]) {
  if (violation === null) return "reason_time";
  return violation <= 0 ? "reason_violated" : "reason_violation";
}
