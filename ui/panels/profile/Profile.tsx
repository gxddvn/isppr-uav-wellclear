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
        {state.mode === "edit" ? <History /> : !state.watching && <Rate rate={frame.rate} />}
      </div>
      {!focus && !folded ? (
        <p className="muted nobody">{text("nobody_yet")}</p>
      ) : folded || !focus || !route ? (
        <Rewinder frame={frame} span={state.watching ? { from: frame.since, to: frame.till } : span} />
      ) : (
        <Chart focus={focus} route={route} span={span}>
          {(held) => !state.watching && <Rewinder frame={frame} span={held} />}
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

function FlightButtons({ frame }: { frame: Frame }) {
  const store = useStore();
  const { scene, watching } = usePageState();
  const { state } = frame;
  const flying = state === "flying";
  const goesOn = state === "paused" && !(watching && isOver(frame));
  return (
    <div className="buttons">
      <Button
        look="main"
        icon={flying ? "pause" : "play"}
        hint={text(flying ? "pause" : goesOn ? "continue" : "start")}
        disabled={!scene?.scenario.aircraft.length}
        onClick={() => store.send({ type: flying ? "pause" : "start" })}
      />
      <Button
        icon={watching ? "again" : "stop"}
        hint={text(watching ? "from_start" : "stop")}
        disabled={state === "stopped"}
        onClick={() => store.send({ type: "stop" })}
      />
      {!watching && (
        <Button
          icon="step"
          hint={text("step_hint")}
          disabled={flying || !scene?.scenario.aircraft.length}
          onClick={() => store.send({ type: "step" })}
        />
      )}
    </div>
  );
}

/** Записаний політ показано до кінця. */
function isOver({ time, till }: Frame): boolean {
  return time >= till && time > 0;
}

function Time({ frame, route }: { frame: Frame; route: Route | undefined }) {
  const { watching } = usePageState();
  const { time, state, till } = frame;
  const now = clock(time);
  const end = watching ? till : route?.ends && time <= route.ends ? route.ends : null;
  return (
    <div className="time">
      <span className="number">{end === null ? now : text("of_time", { now, end: clock(end) })}</span>
      <span className="muted">{text(watching && isOver(frame) ? "flight_over" : state)}</span>
    </div>
  );
}

function Rate({ rate }: { rate: number }) {
  const store = useStore();
  return (
    <label className="muted rate">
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
  );
}

/** Скасувати й повернути правку. */
function History() {
  const store = useStore();
  const { scene, frame } = usePageState();
  const flying = frame?.state === "flying";
  return (
    <div className="history">
      <Button
        icon="undo"
        hint={text("undo")}
        disabled={flying || !scene?.can_undo}
        onClick={() => store.send({ type: "undo" })}
      />
      <Button
        icon="redo"
        hint={text("redo")}
        disabled={flying || !scene?.can_redo}
        onClick={() => store.send({ type: "redo" })}
      />
    </div>
  );
}

/** Повзунок на всю ширину профілю. Далі, ніж записано, перемотати не можна. Лише перегляд — лише показуємо, де ми. */
function Rewinder({ frame: { time, since, till, state }, span: { from, to } }: { frame: Frame; span: Span }) {
  const store = useStore();
  const { watching } = usePageState();
  if (watching) return <progress value={time - from} max={to - from} aria-label={text("altitude_and_time")} />;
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
