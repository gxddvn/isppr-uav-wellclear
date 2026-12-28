// Панель рішення: що загрожує, що радить програма і чому. Політ через неї не зупиняється.

import { useEffect, useState } from "react";
import {
  type Aircraft,
  concernOf,
  declinedOf,
  maneuverOf,
  objectOf,
  type PageState,
  type Threat,
  usePageState,
  useStore,
} from "../../state";
import { apart, maneuverName, objectName, text } from "../../texts";
import { Button, Icon, LevelMark, Segments } from "../../theme";
import "./decision.css";
import { Options } from "./Options";
import { Why } from "./Why";

export function Decision() {
  const store = useStore();
  const state = usePageState();
  const aircraft = concernOf(state);
  const threat = state.threats.find(({ one, other }) => one === aircraft?.id || other === aircraft?.id);
  // Доки миша на панелі, порада не змінюється на чужу: інакше клік дістався б не тому дронові
  const [reading, setReading] = useState(false);
  const shown = aircraft?.id ?? null;
  useEffect(() => store.hold(reading ? shown : null), [store, reading, shown]);
  if (!state.scene) return null;
  return (
    <section
      className="card decision"
      aria-label={text("decision")}
      onPointerEnter={() => setReading(true)}
      onPointerLeave={() => setReading(false)}
    >
      {aircraft && threat ? (
        <Concern aircraft={aircraft} threat={threat} state={state} />
      ) : (
        <div className="calm-now">
          <LevelMark level="calm">{text("all_calm")}</LevelMark>
          {maneuvering(state).length ? <Doing state={state} /> : <p className="muted">{text("advice_here")}</p>}
        </div>
      )}
      {!state.watching && (
        <Segments
          name="control"
          label={text("control")}
          value={state.scene.scenario.control}
          options={[
            ["advise", text("advise")],
            ["act", text("act")],
          ]}
          onChange={(control) => store.send({ type: "set_control", control })}
        />
      )}
    </section>
  );
}

interface ConcernProps {
  readonly aircraft: Aircraft;
  readonly threat: Threat;
  readonly state: PageState;
}

function Concern({ aircraft, threat, state }: ConcernProps) {
  const suggestion = state.suggestions.find(({ id }) => id === aircraft.id);
  const { level, closest, closest_in, meeting, now } = threat;
  const own = threat.one === aircraft.id;
  const other = objectOf(state, own ? threat.other : threat.one);
  const hovers = state.frame?.aircraft.find(({ id }) => id === other?.id)?.speed === 0;
  const higher = Math.round(own ? now.vertical : -now.vertical); // на скільки інший вищий, метри
  return (
    <>
      <header>
        <div>
          <LevelMark level={level}>{text(level)}</LevelMark>
          <Pager aircraft={aircraft} state={state} />
        </div>
        <div>
          <strong className={`number ${level}`}>{apart(closest.distance)}</strong>
          <span className="number when">
            {closest_in < 1 ? text("at_once") : text("through", { seconds: closest_in.toFixed(0) })}
          </span>
        </div>
      </header>
      <p className="muted">
        <b>{objectName(aircraft)}.</b>{" "}
        {other && text(hovers ? "hovers" : meeting === "zone" ? "obstacle" : meeting, { other: objectName(other) })}{" "}
        {text(higher > 0 ? "now_higher" : higher < 0 ? "now_lower" : "now_level", {
          apart: apart(now.distance),
          vertical: `${Math.abs(higher)}`,
        })}
      </p>
      {suggestion ? (
        <Options key={aircraft.id} suggestion={suggestion} time={state.frame?.time ?? 0} />
      ) : (
        <Answered aircraft={aircraft} state={state} />
      )}
      <Why threat={threat} suggestion={suggestion} open={state.watching} />
    </>
  );
}

/** Поради немає: дрон уже маневрує, пораду відхилили або вона не потрібна. */
function Answered({ aircraft: { id }, state }: { aircraft: Aircraft; state: PageState }) {
  const doing = maneuverOf(state, id)?.maneuver;
  if (doing) return <Doing state={state} only={id} />;
  return <p className="answered">{text(declinedOf(state, id) ? "declined" : "no_advice_now")}</p>;
}

/** Хто зараз летить не за маршрутом і що саме робить. */
function maneuvering(state: PageState) {
  return (state.scene?.scenario.aircraft ?? []).flatMap((aircraft) => {
    const maneuver = maneuverOf(state, aircraft.id)?.maneuver;
    return maneuver ? [{ aircraft, maneuver }] : [];
  });
}

function Doing({ state, only }: { state: PageState; only?: string }) {
  const busy = maneuvering(state).filter(({ aircraft }) => !only || only === aircraft.id);
  return (
    <div className="answered">
      {busy.map(({ aircraft, maneuver }) => (
        <p key={aircraft.id} className="doing">
          <Icon name={maneuver.action} />
          {text("doing", { name: objectName(aircraft), maneuver: maneuverName(maneuver).toLocaleLowerCase() })}
        </p>
      ))}
      <p className="muted">{text("comes_back")}</p>
    </div>
  );
}

/** Порад буває кілька. Порядок, як на сцені, щоб сусідні не мінялися місцями. */
function Pager({ aircraft, state: { scene, suggestions } }: { aircraft: Aircraft; state: PageState }) {
  const store = useStore();
  const waiting = (scene?.scenario.aircraft ?? []).filter(({ id }) => suggestions.some((one) => one.id === id));
  const index = waiting.findIndex(({ id }) => id === aircraft.id);
  if (waiting.length < 2 && index >= 0) return null;
  if (!waiting.length) return null;
  const turnTo = (step: number) => {
    const from = index < 0 ? (step > 0 ? -1 : 0) : index;
    store.select(waiting[(from + step + waiting.length) % waiting.length]?.id ?? null);
  };
  return (
    <nav className="pager">
      <Button look="quiet" icon="up" turn={-90} hint={text("previous")} onClick={() => turnTo(-1)} />
      <span title={text("advices_wait", { count: `${waiting.length}` })}>
        {text("advice_of", { index: index < 0 ? "–" : `${index + 1}`, count: `${waiting.length}` })}
      </span>
      <Button look="quiet" icon="up" turn={90} hint={text("next")} onClick={() => turnTo(1)} />
    </nav>
  );
}
