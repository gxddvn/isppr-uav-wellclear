import { type MouseEvent, useState } from "react";
import { type Option, type Suggestion, usePageState, useStore } from "../../state";
import { apart, maneuverName, text } from "../../texts";
import { Button, Icon } from "../../theme";

const SETTLE_MS = 500; // щойно тут з'явилася порада цьому дронові: клік міг призначатися попередньому
const ORDER = ["right", "left", "climb", "descend", "slower", "faster", "hover"];

/**
 * Маневри. Перший радить програма, решта завжди в тому самому порядку: рядок не втече з-під миші. У записаному польоті
 * вибирати нічого, там це просто перелік того, що програма порівняла.
 */
export function Options({ suggestion: { id, options, act_at }, time }: { suggestion: Suggestion; time: number }) {
  const store = useStore();
  const { watching } = usePageState();
  const [appeared] = useState(() => performance.now());
  const [best, ...rest] = options;
  if (!best) return null;
  const others = rest
    .filter(({ maneuver }) => maneuver.action !== "keep") // летіти як зараз — це й означає відхилити пораду
    .toSorted((one, other) => ORDER.indexOf(one.maneuver.action) - ORDER.indexOf(other.maneuver.action));
  const keep = rest.find(({ maneuver }) => maneuver.action === "keep");
  const follow = ({ maneuver }: Option) => store.send({ type: "follow", id, ...maneuver });
  // Після відповіді тут може одразу стояти нова порада: другий клік поспіль її не чіпає
  const once = (answer: () => void) => (click: MouseEvent) => {
    if (click.detail < 2 && performance.now() - appeared > SETTLE_MS) answer();
  };
  const stay = best.maneuver.action === "keep"; // приймати нічого: краще нічого не змінювати
  return (
    <div className="options">
      <div className="muted names">
        <span>{text("maneuver")}</span>
        <span>{text("pass_at")}</span>
      </div>
      {stay || watching ? (
        <p className="stay">
          <Words option={best} />
        </p>
      ) : (
        <Choice option={best} best onClick={once(() => follow(best))} />
      )}
      {act_at !== null && !stay && (
        <p className="countdown" role="timer">
          {act_at > time ? text("acts_in", { seconds: `${Math.ceil(act_at - time)}` }) : text("acts_now")}
        </p>
      )}
      <ul>
        {watching && !stay && keep && (
          <li>
            <Choice option={keep} onClick={null} />
          </li>
        )}
        {others.map((option) => (
          <li key={option.maneuver.action}>
            <Choice option={option} onClick={watching ? null : once(() => follow(option))} />
          </li>
        ))}
      </ul>
      {!stay && !watching && (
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
      )}
    </div>
  );
}

interface ChoiceProps {
  readonly option: Option;
  readonly best?: boolean;
  readonly onClick: ((click: MouseEvent) => void) | null; // null — лише показати
}

function Choice({ option, best, onClick }: ChoiceProps) {
  const title = option.safe ? undefined : text("not_safe");
  if (!onClick)
    return (
      <p className="choice" title={title}>
        <Words option={option} />
      </p>
    );
  return (
    <Button className={`choice${best ? " best" : ""}`} title={title} onClick={onClick}>
      <Words option={option} />
    </Button>
  );
}

function Words({ option: { maneuver, closest, safe } }: { option: Option }) {
  return (
    <>
      <Icon name={maneuver.action} />
      <span>{maneuverName(maneuver)}</span>
      {!safe && <Icon name="warning" />}
      <span className="number">{closest ? apart(closest.distance) : text("nobody_near")}</span>
    </>
  );
}
