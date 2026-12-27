import { type Aircraft, CANNOT_HOVER, stopsOf, usePageState, useStore } from "../../state";
import { text } from "../../texts";
import { Button, Icon } from "../../theme";
import { Amount } from "./Amount";
import { useChange } from "./change";

const ENDS = ["hover", "repeat", "back", "ahead"] as const;

/** Маршрут списком: висота кожної точки, швидкість до вибраної й що робити в кінці. */
export function RoutePoints({ aircraft, paused }: { aircraft: Aircraft; paused: boolean }) {
  const { adding } = usePageState();
  const store = useStore();
  const stops = stopsOf(aircraft);
  const last = stops.length - 1;
  return (
    <section className="route" aria-label={text("route_points")}>
      {last > 0 && (
        <>
          <h3>{text("route_points")}</h3>
          <ol>
            {stops.map(({ altitude }, point) => (
              <Point
                // biome-ignore lint/suspicious/noArrayIndexKey: точка — це і є її номер, іншого імені в неї немає
                key={point}
                {...{ aircraft, point, altitude, paused }}
                role={text(point === 0 ? "point_start" : point === last ? "point_last" : "point_turn")}
              />
            ))}
          </ol>
        </>
      )}
      <button
        type="button"
        className="add-point"
        aria-pressed={adding}
        onClick={({ detail }) => (detail ? store.addPoints(!adding) : store.addPointInMiddle())}
      >
        {!adding && <Icon name="plus" />}
        {text(adding ? "enough_points" : "add_point")}
      </button>
      {adding ? (
        <p className="muted hint">{text("add_point_hint")}</p>
      ) : (
        last > 0 && <p className="muted hint">{text("point_hint")}</p>
      )}
      {last > 0 && <AtEnd aircraft={aircraft} />}
    </section>
  );
}

interface PointProps {
  readonly aircraft: Aircraft;
  readonly point: number;
  readonly altitude: number;
  readonly role: string;
  readonly paused: boolean;
}

function Point({ aircraft: { id, route, speed }, point, altitude, role, paused }: PointProps) {
  const store = useStore();
  const { point: chosen } = usePageState();
  const number = point + 1;
  const select = () => chosen !== point && store.select(id, point);
  const change = async (part: Parameters<typeof store.changePoint>[1]) => {
    const reply = await store.changePoint(point, part);
    return reply?.refused ? reply : null;
  };
  return (
    <li className={chosen === point ? "chosen" : undefined} onFocus={select}>
      <button type="button" className="stop" aria-pressed={chosen === point} onClick={select}>
        <span className="number">{number}</span>
        {role}
      </button>
      {paused && !point ? (
        <span className="number still">{text("metres", { value: altitude.toFixed(0) })}</span>
      ) : (
        <Amount
          name="altitude"
          label={text("point_altitude", { number: `${number}` })}
          unit="m"
          quiet
          step={5}
          value={altitude}
          onCommit={(value) => change({ altitude: value })}
        />
      )}
      {point > 0 && chosen === point && (
        <div className="more">
          <Amount
            name="speed"
            unit="kmh"
            value={route[point - 1]?.speed ?? null}
            usual={speed}
            onCommit={(value) => change({ speed: value })}
            onClear={() => change({ speed: null })}
          />
          <Button look="quiet" icon="remove" hint={text("remove_point")} onClick={() => store.removePoint(point)} />
        </div>
      )}
    </li>
  );
}

function AtEnd({ aircraft: { id, kind, at_end } }: { aircraft: Aircraft }) {
  const change = useChange();
  const able = ENDS.filter((end) => end !== "hover" || !CANNOT_HOVER.includes(kind));
  return (
    <label className="at-end">
      {text("at_end")}
      <select
        value={at_end}
        onChange={({ target }) => change({ type: "change_aircraft", id, at_end: target.value as Aircraft["at_end"] })}
      >
        {able.map((end) => (
          <option key={end} value={end}>
            {text(`end_${end}`)}
          </option>
        ))}
      </select>
    </label>
  );
}
