import { Decision } from "../panels/decision/Decision";
import { Panels } from "../panels/Panels";
import { Scene } from "../scene";
import { usePageState } from "../state";
import { text } from "../texts";
import { Bar } from "./Bar";
import { MapNotice } from "./MapNotice";
import { Numbers } from "./Numbers";

/** Сцена й панелі програми. Лише подивитися: Store знає про це, і панелі не показують нічого, що міняє сцену. */
export function Preview() {
  return (
    <>
      <Scene />
      <Panels
        bar={
          <>
            <Bar />
            <Numbers />
          </>
        }
        notice={<MapNotice />}
      >
        <Decision />
      </Panels>
      <Opening />
    </>
  );
}

/** Доки запис польоту вантажиться. Те саме, що й у preview.html до появи React. */
function Opening() {
  const { frame, refused } = usePageState();
  if (frame) return null;
  return (
    <div className="card opening">
      <b>Omyn</b>
      {refused ? <p role="alert">{text("no_flight_here")}</p> : <progress />}
    </div>
  );
}
