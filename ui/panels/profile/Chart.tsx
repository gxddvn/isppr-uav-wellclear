// Малюнок профілю: маршрут, найнижча дозволена висота, перешкоди поруч, місце зближення й порада. Усе приходить готовим.

import { memo, type ReactNode, useLayoutEffect, useRef, useState } from "react";
import {
  type Aircraft,
  type Obstacle,
  objectOf,
  type PageState,
  type Route,
  type Suggestion,
  type Threat,
  usePageState,
} from "../../state";
import { apart, clock, maneuverName, objectName, text } from "../../texts";
import { altitudeAt, cut, fitting, heightsUpTo, marksOf, type Span, steps } from "./scale";

const EDGE = { top: 10, bottom: 22, left: 42, right: 14 }; // поле навколо малюнка: там підписи, точок екрана
const LETTER = 7.4; // ширина знака в підписах профілю, точок екрана
const ADVICE_S = 40; // стільки секунд поради видно й на сцені
const ASIDE_M = 200; // далі перешкода шляху не стосується

interface Plan {
  readonly width: number;
  readonly height: number;
  readonly span: Span;
  readonly highest: number;
}

const across = ({ width, span }: Plan, time: number) =>
  EDGE.left + ((time - span.from) / (span.to - span.from)) * (width - EDGE.left - EDGE.right);
const up = ({ height, highest }: Plan, altitude: number) =>
  height - EDGE.bottom - (Math.max(altitude, 0) / highest) * (height - EDGE.top - EDGE.bottom);
const line = (plan: Plan, points: readonly { time: number; altitude: number }[]) =>
  points.map(({ time, altitude }) => `${across(plan, time).toFixed(1)},${up(plan, altitude).toFixed(1)}`).join(" ");

interface ChartProps {
  readonly focus: Aircraft;
  readonly route: Route;
  readonly span: Span;
  readonly children: (span: Span) => ReactNode; // повзунок поверх малюнка
}

export function Chart({ focus, route, span: wanted, children }: ChartProps) {
  const state = usePageState();
  const box = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });
  const [held, setHeld] = useState<Span | null>(null); // доки тягнуть повзунок, малюнок стоїть на місці
  useLayoutEffect(() => {
    if (!box.current) return;
    const watch = new ResizeObserver(([entry]) => {
      if (entry) setSize({ width: entry.contentRect.width, height: entry.contentRect.height });
    });
    watch.observe(box.current);
    return () => watch.disconnect();
  }, []);

  const span = held ?? wanted;
  const obstacles = route.nearby.flatMap(({ obstacle, time, away }) => {
    const found = objectOf(state, obstacle) as Obstacle | null;
    return found && away < ASIDE_M && time >= span.from && time <= span.to ? [{ obstacle: found, time, away }] : [];
  });
  const heights = heightsUpTo(
    Math.max(
      ...[...route.points, ...route.floor].map(({ altitude }) => altitude),
      ...obstacles.map((one) => one.obstacle.top),
    ),
  );
  const plan = { ...size, span, highest: heights.at(-1) ?? 1 };
  return (
    <div
      className="chart"
      ref={box}
      onPointerDownCapture={() => setHeld(wanted)}
      onPointerUpCapture={() => setHeld(null)}
      onPointerCancelCapture={() => setHeld(null)}
    >
      {size.width > 0 && (
        <svg width={size.width} height={size.height} aria-hidden="true">
          <Scale plan={plan} heights={heights} route={route} now={state.frame?.time ?? 0} />
          <Floor plan={plan} route={route} />
          <Obstacles plan={plan} obstacles={obstacles} />
          <Flight plan={plan} focus={focus} route={route} state={state} />
        </svg>
      )}
      {children(span)}
    </div>
  );
}

/** Лінії висоти й підписи часу внизу. */
function Scale({ plan, heights, route, now }: { plan: Plan; heights: number[]; route: Route; now: number }) {
  const times = [now, ...marksOf(route, plan.span)].filter((time) => time >= plan.span.from && time <= plan.span.to);
  const marks = fitting(times.map((time) => ({ time, x: across(plan, time), width: clock(time).length * LETTER })));
  return (
    <g className="scale">
      {heights.map((height) => (
        <g key={height}>
          <line x1={EDGE.left} x2={plan.width - EDGE.right} y1={up(plan, height)} y2={up(plan, height)} />
          <text x={EDGE.left - 8} y={up(plan, height) + 4} textAnchor="end">
            {height}
          </text>
        </g>
      ))}
      {marks.map(({ time, x }, index) => (
        <text
          key={index === 0 ? "now" : time}
          className={index === 0 ? "now" : undefined}
          x={x}
          y={plan.height - 5}
          textAnchor="middle"
        >
          {clock(time)}
        </text>
      ))}
    </g>
  );
}

/** Нижче цієї лінії літати не можна. */
const Floor = memo(function Floor({ plan, route }: { plan: Plan; route: Route }) {
  const lowest = steps(route.floor, plan.span);
  const [last] = lowest.slice(-1);
  if (!last) return null;
  const shape = `${line(plan, [{ time: plan.span.from, altitude: 0 }, ...lowest, { time: plan.span.to, altitude: 0 }])}`;
  return (
    <g className="floor">
      <defs>
        <pattern id="hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <line x1="0" x2="0" y1="0" y2="7" />
        </pattern>
      </defs>
      <polygon points={shape} fill="url(#hatch)" />
      <polyline points={line(plan, lowest)} />
      <text x={plan.width - EDGE.right - 4} y={up(plan, last.altitude) - 5} textAnchor="end">
        {text("lowest", { value: last.altitude.toFixed(0) })}
      </text>
    </g>
  );
});

interface Seen {
  readonly obstacle: Obstacle;
  readonly time: number;
  readonly away: number;
}

function Obstacles({ plan, obstacles }: { plan: Plan; obstacles: readonly Seen[] }) {
  const drawn = obstacles.map(({ obstacle, time, away }) => {
    const where = away < 1 ? text("on_the_way") : text("aside", { value: away.toFixed(0) });
    const words = `${objectName(obstacle)}, ${where}`;
    const x = across(plan, time);
    const width = words.length * LETTER;
    const left = x + width + 20 > plan.width; // праворуч підпис не поміститься
    return { obstacle, at: x, words, left, width, x: x + ((left ? -1 : 1) * width) / 2 };
  });
  const written = new Set(fitting(drawn));
  return drawn.map((one) => {
    const { obstacle, at, words, left } = one;
    const [top, bottom] = [up(plan, obstacle.top), up(plan, obstacle.bottom)];
    const zone = obstacle.kind === "zone";
    return (
      <g key={obstacle.id} className={zone ? "obstacle zone" : "obstacle"}>
        {zone ? (
          <rect x={at - 9} y={top} width={18} height={Math.max(bottom - top, 2)} />
        ) : (
          <path d={`M${at - 6} ${bottom} L${at} ${top} L${at + 6} ${bottom} M${at - 4} ${(bottom * 2 + top) / 3} h8`} />
        )}
        {written.has(one) && (
          <text x={at + (left ? -12 : 12)} y={(top + bottom * 2) / 3} textAnchor={left ? "end" : "start"}>
            {words}
          </text>
        )}
      </g>
    );
  });
}

interface FlightProps {
  readonly plan: Plan;
  readonly focus: Aircraft;
  readonly route: Route;
  readonly state: PageState;
}

/** Пройдене суцільно, попереду штрихами, як і на сцені. */
function Flight({ plan, focus, route, state: { frame, threats, suggestions } }: FlightProps) {
  const now = frame?.time ?? 0;
  const altitude = frame?.aircraft.find(({ id }) => id === focus.id)?.altitude ?? altitudeAt(route.points, now);
  const threat = threats.find(({ one, other }) => one === focus.id || other === focus.id);
  const suggestion = suggestions.find(({ id }) => id === focus.id);
  const { from, to } = plan.span;
  const at = { x: across(plan, now), y: up(plan, altitude) };
  const name = `${objectName(focus)}, ${text("metres", { value: altitude.toFixed(0) })}`;
  const cameDown = altitudeAt(route.points, now - 15) > altitude + 1; // тоді над точкою лежить пройдений шлях
  const crowded = at.x - name.length * LETTER < EDGE.left; // ліворуч підпис не поміститься
  return (
    <g className="flight-line">
      <polyline className="ahead" points={line(plan, cut(route.points, { from: Math.max(now, from), to }))} />
      <polyline points={line(plan, cut(route.points, { from, to: Math.min(now, to) }))} />
      {route.ends !== null &&
        route.passed.map(({ point, time }) => (
          <circle
            key={`${point} ${time}`}
            cx={across(plan, time)}
            cy={up(plan, altitudeAt(route.points, time))}
            r="5"
          />
        ))}
      {suggestion && <Advice plan={plan} suggestion={suggestion} now={now} />}
      {threat && <Meeting plan={plan} threat={threat} time={now + threat.closest_in} route={route} />}
      <line className="now" x1={at.x} x2={at.x} y1={EDGE.top} y2={plan.height - EDGE.bottom} />
      <circle className="now" cx={at.x} cy={at.y} r="6" />
      <text x={at.x + (crowded ? 12 : -12)} y={at.y + (cameDown ? 20 : -11)} textAnchor={crowded ? "start" : "end"}>
        {name}
      </text>
    </g>
  );
}

function Advice({ plan, suggestion, now }: { plan: Plan; suggestion: Suggestion; now: number }) {
  const best = suggestion.options[0]?.maneuver;
  if (!best || best.action === "keep") return null;
  const path = suggestion.path.map(([, , altitude], second) => ({ time: suggestion.since + second, altitude }));
  const span = { from: Math.max(now, plan.span.from), to: Math.min(suggestion.since + ADVICE_S, plan.span.to) };
  const points = cut(path, span);
  const end = points.at(-1);
  if (!end) return null;
  return (
    <g className="advised">
      <polyline points={line(plan, points)} />
      <text x={across(plan, end.time)} y={up(plan, end.altitude) + 17} textAnchor="end">
        {maneuverName(best)}
      </text>
    </g>
  );
}

function Meeting({ plan, threat, time, route }: { plan: Plan; threat: Threat; time: number; route: Route }) {
  if (time > plan.span.to) return null;
  const words = text(threat.closest_in < 1 ? "apart_now" : "apart_in", {
    apart: apart(threat.closest.distance),
    seconds: threat.closest_in.toFixed(0),
  });
  const [x, y] = [across(plan, time), up(plan, altitudeAt(route.points, time))];
  const left = x + words.length * LETTER > plan.width - EDGE.right;
  return (
    <g className={`meeting ${threat.level}`}>
      <path d={`M${x - 6} ${y - 6} l12 12 m0 -12 l-12 12`} />
      <text x={x + (left ? -6 : 6)} y={y - 11} textAnchor={left ? "end" : "start"}>
        {words}
      </text>
    </g>
  );
}
