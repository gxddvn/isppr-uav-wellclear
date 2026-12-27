import { useState } from "react";
import { type Frame, focusOf, RATES, type Route, usePageState, useStore } from "../../state";
import { clock, text } from "../../texts";
import { Button } from "../../theme";
import { Chart } from "./Chart";
import "./profile.css";
import { type Span, spanOf } from "./scale";

/** Профіль висоти: він же показує час і перемотує політ. */
export function Profile({ frame }: { frame: Frame }) {
  const state = usePageState();
  const [folded, setFolded] = useState(false);
  const focus = focusOf(state);
  const route = state.routes.find(({ aircraft }) => aircraft === focus?.id);
  const span = route ? spanOf(route, frame.time) : { from: frame.since, to: Math.max(frame.till, frame.since + 1) };
  return (
    <section className={`card profile${folded ? " folded" : ""}`} aria-label={text("altitude_and_time")}>
      <div className="flight">
        {!folded && <h2>{text("altitude_and_time")}</h2>}
        <FlightButtons frame={frame} />
        <Time frame={frame} route={route} />
      </div>
      {folded || !focus || !route ? (
        <Rewinder frame={frame} span={span} />
      ) : (
        <Chart focus={focus} route={route} span={span}>
          {(held) => <Rewinder frame={frame} span={held} />}
        </Chart>
      )}
      <Button
        className="fold"
        look="quiet"
        icon={folded ? "up" : "down"}
        hint={text(folded ? "expand" : "collapse")}
        aria-expanded={!folded}
        onClick={() => setFolded(!folded)}
      />
    </section>
  );
}

function FlightButtons({ frame: { state } }: { frame: Frame }) {
  const store = useStore();
  const flying = state === "flying";
  return (
    <div className="buttons">
      <Button
        look="main"
        icon={flying ? "pause" : "play"}
        hint={text(flying ? "pause" : state === "paused" ? "continue" : "start")}
        onClick={() => store.send({ type: flying ? "pause" : "start" })}
      />
      <Button
        icon="stop"
        hint={text("stop")}
        disabled={state === "stopped"}
        onClick={() => store.send({ type: "stop" })}
      />
      <Button icon="step" hint={text("step_hint")} disabled={flying} onClick={() => store.send({ type: "step" })} />
    </div>
  );
}

function Time({ frame: { time, state, rate }, route }: { frame: Frame; route: Route | undefined }) {
  const store = useStore();
  const now = clock(time);
  return (
    <div className="time">
      <span className="number">
        {route?.ends && time <= route.ends ? text("of_time", { now, end: clock(route.ends) }) : now}
      </span>
      <span className="muted">{text(state)}</span>
      <label className="muted">
        {text("rate")}
        <select
          className="number"
          title={text("rate_hint")}
          value={rate}
          onChange={({ target }) => store.send({ type: "set_rate", rate: Number(target.value) })}
        >
          {RATES.map((one) => (
            <option key={one} value={one}>
              {text("times", { value: `${one}` })}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}

/** Повзунок на всю ширину профілю. Далі, ніж записано, перемотати не можна. */
function Rewinder({ frame: { time, since, till, state }, span: { from, to } }: { frame: Frame; span: Span }) {
  const store = useStore();
  return (
    <input
      type="range"
      className="rewinder"
      aria-label={text("rewind_hint")}
      title={state === "stopped" ? undefined : text("rewind_hint")}
      disabled={state === "stopped"}
      min={from}
      max={to}
      step="any" // інакше браузер округлить час сам, і React прийме це за рух повзунка
      value={time}
      aria-valuetext={clock(time)}
      onChange={({ target }) => store.rewind(Math.min(Math.max(Number(target.value), since), till))}
    />
  );
}
