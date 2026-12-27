// Картка вибраного: точні числа, копія й видалення. Нічого не вибрано — те, що стосується всієї сцени.

import { useEffect, useState } from "react";
import {
  type Aircraft,
  type AircraftNow,
  type Obstacle,
  objectOf,
  type Route,
  usePageState,
  useStore,
} from "../../state";
import { clock, distance, objectName, text } from "../../texts";
import { Button } from "../../theme";
import { useChange } from "./change";
import "./editor.css";
import { Amount } from "./Amount";
import { RoutePoints } from "./RoutePoints";
import { SceneCard } from "./SceneCard";

export function Properties() {
  const state = usePageState();
  const object = objectOf(state, state.selected);
  if (!object) return <SceneCard />;
  const now = state.frame?.aircraft.find(({ id }) => id === object.id);
  return (
    <section className="card properties" aria-label={objectName(object)}>
      <Name key={object.id} object={object} />
      {"start" in object ? (
        now && (
          <AircraftNumbers
            key={object.id} // інакше недописане число перейшло б у поле іншого апарата
            aircraft={object}
            now={now}
            route={state.routes.find(({ aircraft }) => aircraft === object.id)}
            paused={state.frame?.state === "paused"}
          />
        )
      ) : (
        <ObstacleNumbers key={object.id} obstacle={object} />
      )}
      <Actions id={object.id} />
    </section>
  );
}

/** Назва в заголовку: її можна змінити, а порожня повертає звичайну. */
function Name({ object }: { object: Aircraft | Obstacle }) {
  const store = useStore();
  const usual = objectName({ ...object, name: null });
  const [typed, setTyped] = useState(object.name ?? "");
  useEffect(() => setTyped(object.name ?? ""), [object.name]);
  const commit = () => {
    if (typed.trim() === (object.name ?? "")) return;
    store.send({ type: "start" in object ? "change_aircraft" : "change_obstacle", id: object.id, name: typed.trim() });
  };
  return (
    <input
      className="name"
      aria-label={text("name")}
      title={text("name_hint")}
      placeholder={usual}
      value={typed}
      maxLength={60}
      onChange={({ target }) => setTyped(target.value)}
      onBlur={commit}
      onKeyDown={({ key, currentTarget }) => key === "Enter" && currentTarget.blur()}
    />
  );
}

interface AircraftProps {
  readonly aircraft: Aircraft;
  readonly now: AircraftNow;
  readonly route: Route | undefined;
  readonly paused: boolean;
}

function AircraftNumbers({ aircraft, now, route, paused }: AircraftProps) {
  const change = useChange();
  const { id, speed } = aircraft;
  const inRoute = aircraft.route.length > 0 && !paused; // висота старту — у списку точок, а дивиться він на першу з них
  return (
    <>
      <p className="muted">
        {route?.length && route.ends
          ? text("route_of", { length: distance(route.length), time: clock(route.ends) })
          : text("no_route")}
      </p>
      <div className="numbers">
        <Amount
          name="speed"
          unit="kmh"
          value={speed}
          onCommit={(value) => change({ type: "change_aircraft", id, speed: value })}
        />
        {inRoute ? null : (
          <Amount
            name="altitude"
            unit="m"
            step={5}
            value={now.altitude}
            onCommit={(value) => change({ type: "move_aircraft", id, altitude: value })}
          />
        )}
        {inRoute ? null : (
          <Amount
            name="course"
            unit="deg"
            step={5}
            value={now.course}
            onCommit={(value) => change({ type: "move_aircraft", id, course: ((value % 360) + 360) % 360 })}
          />
        )}
      </div>
      {paused && <p className="muted hint">{text("only_this_flight")}</p>}
      <RoutePoints aircraft={aircraft} paused={paused} />
    </>
  );
}

function ObstacleNumbers({ obstacle: { id, kind, top, bottom, radius } }: { obstacle: Obstacle }) {
  const change = useChange();
  const send = (part: Partial<Record<"top" | "bottom" | "radius", number>>) =>
    change({ type: "change_obstacle", id, ...part });
  return (
    <div className="numbers">
      <Amount name="top" unit="m" step={5} value={top} onCommit={(value) => send({ top: value })} />
      {kind === "zone" && (
        <Amount name="bottom" unit="m" step={5} value={bottom} onCommit={(value) => send({ bottom: value })} />
      )}
      <Amount
        name={kind === "crane" ? "jib" : "radius"}
        unit="m"
        value={radius}
        onCommit={(value) => send({ radius: value })}
      />
    </div>
  );
}

function Actions({ id }: { id: string }) {
  const store = useStore();
  return (
    <div className="actions">
      <Button icon="copy" onClick={() => store.copy(id)}>
        {text("copy")}
      </Button>
      <Button icon="remove" onClick={() => store.send({ type: "remove", id })}>
        {text("remove")}
      </Button>
    </div>
  );
}
