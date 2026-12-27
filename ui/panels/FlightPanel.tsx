// Панель каркаса: чи йде політ і кого вибрано. Справжні панелі робить UW-UI-003.

import { type PageState, usePageState, useStore } from "../state";
import { decimal, text } from "../texts";
import { Button } from "../theme";
import "./panels.css";

export function FlightPanel() {
  const store = useStore();
  const state = usePageState();
  const { frame, refused, problem } = state;
  if (!frame) return null;
  const flying = frame.state === "flying";
  return (
    <section className="panel card">
      <div className="time number">{text("seconds", { value: decimal(frame.time) })}</div>
      <div>{text(frame.state)}</div>
      <div className="buttons">
        {flying ? (
          <Button look="main" icon="pause" onClick={() => store.send({ type: "pause" })}>
            {text("pause")}
          </Button>
        ) : (
          <Button look="main" icon="play" onClick={() => store.send({ type: "start" })}>
            {text(frame.state === "paused" ? "continue" : "start")}
          </Button>
        )}
        <Button icon="stop" disabled={frame.state === "stopped"} onClick={() => store.send({ type: "stop" })}>
          {text("stop")}
        </Button>
      </div>
      <p>{chosen(state)}</p>
      {refused && <p className="problem">{text(refused)}</p>}
      {problem && <p className="problem">{text(problem)}</p>}
    </section>
  );
}

function chosen({ selected, scene }: PageState): string {
  const aircraft = scene?.scenario.aircraft.find(({ id }) => id === selected);
  return aircraft ? `${text(aircraft.kind)} ${aircraft.number}` : text("click_hint");
}
