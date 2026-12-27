import { type PointerEvent, useState } from "react";
import { type Aircraft, HIGHEST, type Route, snapped, usePageState, useStore } from "../../state";
import { objectName, text } from "../../texts";
import { across, EDGE, line, type Plan, up } from "./plan";

const REACH = 13; // точок екрана навколо кружечка, куди ще можна влучити
const CLICK = 4; // менший рух миші — це клік: рука ледь здригнулася
const LIFT = 21; // вільне місце над кружечком для стрілки

interface HeightsProps {
  readonly plan: Plan;
  readonly aircraft: Aircraft;
  readonly route: Route;
}

interface Drag {
  readonly point: number;
  readonly altitude: number;
}

/** Висоти точок маршруту: кружечки тягнуть угору й униз. Нуль — сам апарат. Програма дізнається, коли відпустять. */
export function Heights({ plan, aircraft, route }: HeightsProps) {
  const store = useStore();
  const { frame, selected, point: chosen } = usePageState();
  const [drag, setDrag] = useState<Drag | null>(null);
  const now = frame?.aircraft.find(({ id }) => id === aircraft.id);
  if (!frame || !now) return null;
  const ahead = aircraft.route.flatMap(({ altitude }, index) => {
    const passed = route.passed.find(({ point, time }) => point === index && time > frame.time);
    return passed && passed.time <= plan.span.to ? [{ point: index + 1, time: passed.time, altitude }] : [];
  });
  const stops = [{ point: 0, time: frame.time, altitude: now.altitude }, ...ahead].map((stop) =>
    stop.point === drag?.point ? { ...stop, altitude: drag.altitude } : stop,
  );
  const perPixel = plan.highest / Math.max(plan.height - EDGE.top - EDGE.bottom, 1);

  const take = (point: number, from: number) => (press: PointerEvent<SVGCircleElement>) => {
    if (press.button !== 0) return;
    const circle = press.currentTarget;
    circle.setPointerCapture(press.pointerId);
    store.select(aircraft.id, point);
    const release = new AbortController();
    const { signal } = release;
    let altitude = from;
    const move = ({ clientY }: globalThis.PointerEvent) => {
      const by = press.clientY - clientY;
      altitude = Math.abs(by) < CLICK ? from : snapped(from + by * perPixel, perPixel, { least: 0, most: HIGHEST });
      setDrag({ point, altitude });
    };
    const drop = async () => {
      release.abort();
      if (altitude !== from) await store.changePoint(point, { altitude });
      setDrag(null); // лише тепер: доки програма відповідає, на профілі вже нова висота
    };
    const cancel = () => {
      release.abort();
      setDrag(null);
    };
    const forget = (key: KeyboardEvent) => {
      if (key.key !== "Escape") return;
      key.stopPropagation();
      cancel();
    };
    circle.addEventListener("pointermove", move, { signal });
    circle.addEventListener("pointerup", drop, { signal });
    circle.addEventListener("pointercancel", cancel, { signal });
    window.addEventListener("keydown", forget, { signal, capture: true });
  };

  return (
    <svg className="heights" width={plan.width} height={plan.height} aria-hidden="true">
      {drag && <polyline points={line(plan, stops)} />}
      {stops.map(({ point, time, altitude }) => {
        const [x, y] = [across(plan, time), Math.max(up(plan, altitude), EDGE.top)];
        const height = text("metres", { value: altitude.toFixed(0) });
        const flying = point === 0 && frame.state !== "stopped"; // тоді це вже не старт, а де апарат зараз
        const place = flying ? height : `${point + 1}: ${height}`;
        const words = aircraft.route.length ? place : `${objectName(aircraft)}, ${height}`;
        const taken = drag ? drag.point === point : selected === aircraft.id && chosen === point;
        return (
          <g key={point} className={taken ? "chosen" : undefined}>
            {taken && (
              <path d={`M${x} ${y - 9} V${y - LIFT} m-4 4 l4 -4 l4 4 M${x} ${y + 9} V${y + LIFT} m-4 -4 l4 4 l4 -4`} />
            )}
            <circle className="dot" cx={x} cy={y} r={taken ? 7 : 5.5} />
            <text x={x + (x > plan.width - 90 ? -13 : 13)} y={y - 9} textAnchor={x > plan.width - 90 ? "end" : "start"}>
              {words}
            </text>
            <circle
              className="reach"
              data-point={point}
              cx={x}
              cy={y}
              r={REACH}
              onPointerDown={take(point, altitude)}
            />
          </g>
        );
      })}
    </svg>
  );
}
