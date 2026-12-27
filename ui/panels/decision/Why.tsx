import type { Suggestion, Threat } from "../../state";
import { text } from "../../texts";

interface WhyProps {
  readonly threat: Threat;
  readonly criterion: Suggestion["criterion"] | undefined;
}

/** Чому це небезпечно і як вибрано маневр. Складові — від найважливішої, головну видно одразу. */
export function Why({ threat: { risk, reasons, violation_in }, criterion }: WhyProps) {
  const [main, ...rest] = reasons.map(({ code, value }) =>
    text(code === "time" ? timeReason(violation_in) : `reason_${code}`, {
      value: code === "time" ? `${Math.ceil(value)}` : Math.abs(value).toFixed(0),
    }),
  );
  return (
    <details className="why">
      <summary>{text("why", { reason: main ?? "" })}</summary>
      <p>{[text("risk", { value: (risk * 100).toFixed(0) }), ...rest].join(", ")}.</p>
      {criterion && <p>{text(criterion)}</p>}
    </details>
  );
}

/** Час рахуємо до порушення, а якщо його не буде — до найближчої точки. */
function timeReason(violation: Threat["violation_in"]) {
  if (violation === null) return "reason_time";
  return violation <= 0 ? "reason_violated" : "reason_violation";
}
