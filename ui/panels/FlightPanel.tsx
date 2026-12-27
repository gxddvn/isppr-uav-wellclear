// Панель каркаса: чи йде політ і чи дійшов клік до програми. Справжні панелі робить UW-UI-003.

import { type PageState, usePageState, useStore } from "../state";
import { decimal, text } from "../texts";

export function FlightPanel() {
  const store = useStore();
  const state = usePageState();
  const { frame, refused, problem } = state;
  if (!frame) return null;
  const flying = frame.state === "flying";
  return (
    <section className="panel">
      <div className="time">{text("seconds", { value: decimal(frame.time) })}</div>
      <div>{text(frame.state)}</div>
      <div className="buttons">
        {flying ? (
          <button type="button" className="main" onClick={() => store.send({ type: "pause" })}>
            {text("pause")}
          </button>
        ) : (
          <button type="button" className="main" onClick={() => store.send({ type: "start" })}>
            {text(frame.state === "paused" ? "continue" : "start")}
          </button>
        )}
        <button type="button" disabled={frame.state === "stopped"} onClick={() => store.send({ type: "stop" })}>
          {text("stop")}
        </button>
      </div>
      <p>{answer(state)}</p>
      {refused && <p className="problem">{text(refused)}</p>}
      {problem && <p className="problem">{text(problem)}</p>}
    </section>
  );
}

function answer({ marked, scene }: PageState): string {
  const aircraft = scene?.aircraft.find(({ id }) => id === marked?.aircraft);
  if (!marked || !aircraft) return text("click_hint");
  return text("marked", { name: `${text(aircraft.kind)} ${aircraft.number}`, time: decimal(marked.time) });
}
