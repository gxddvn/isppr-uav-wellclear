import type { MouseEvent } from "react";
import { type Option, type Suggestion, useStore } from "../../state";
import { apart, maneuverName, text } from "../../texts";
import { Button, Icon } from "../../theme";

const ORDER = ["right", "left", "climb", "descend", "slower", "faster", "hover"];

/** Маневри. Перший радить програма, решта завжди в тому самому порядку: рядок не втече з-під миші. */
export function Options({ suggestion: { id, options, act_at }, time }: { suggestion: Suggestion; time: number }) {
  const store = useStore();
  const [best, ...rest] = options;
  if (!best) return null;
  const others = rest
    .filter(({ maneuver }) => maneuver.action !== "keep") // летіти як зараз — це й означає відхилити пораду
    .toSorted((one, other) => ORDER.indexOf(one.maneuver.action) - ORDER.indexOf(other.maneuver.action));
  const keep = rest.find(({ maneuver }) => maneuver.action === "keep");
  const follow = ({ maneuver: { action, amount } }: Option) => store.send({ type: "follow", id, action, amount });
  // Після відповіді тут одразу стоїть порада іншому дронові: другий клік поспіль її не чіпає
  const once = (answer: () => void) => (click: MouseEvent) => {
    if (click.detail < 2) answer();
  };
  return (
    <div className="options">
      <div className="muted names">
        <span>{text("maneuver")}</span>
        <span>{text("pass_at")}</span>
      </div>
      <Choice option={best} best onClick={once(() => follow(best))} />
      {act_at !== null && best.maneuver.action !== "keep" && (
        <p className="countdown" role="timer">
          {act_at > time ? text("acts_in", { seconds: `${Math.ceil(act_at - time)}` }) : text("acts_now")}
        </p>
      )}
      <ul>
        {others.map((option) => (
          <li key={option.maneuver.action}>
            <Choice option={option} onClick={once(() => follow(option))} />
          </li>
        ))}
      </ul>
      <Button
        className="choice"
        look="quiet"
        icon="close"
        title={text("decline_hint")}
        onClick={once(() => store.send({ type: "decline", id }))}
      >
        <span>{text("decline")}</span>
        {keep?.closest && <span className="number">{apart(keep.closest.distance)}</span>}
      </Button>
    </div>
  );
}

interface ChoiceProps {
  readonly option: Option;
  readonly best?: boolean;
  readonly onClick: (click: MouseEvent) => void;
}

function Choice({ option, best, onClick }: ChoiceProps) {
  const { maneuver, closest, safe } = option;
  return (
    <Button
      className={`choice${best ? " best" : ""}`}
      icon={maneuver.action}
      title={safe ? undefined : text("not_safe")}
      onClick={onClick}
    >
      <span>{maneuverName(maneuver)}</span>
      {!safe && <Icon name="warning" />}
      <span className="number">{closest ? apart(closest.distance) : text("nobody_near")}</span>
    </Button>
  );
}
