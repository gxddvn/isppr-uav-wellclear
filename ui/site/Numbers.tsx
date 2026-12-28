import { type Aircraft, focusOf, objectOf, type PageState, usePageState } from "../state";
import { apart, KMH, objectName, text } from "../texts";

/** Дані апарата, про якого зараз ідеться: вибраного, а якщо не вибрано — того, кому потрібне рішення. */
export function Numbers() {
  const state = usePageState();
  const focus = focusOf(state);
  const now = state.frame?.aircraft.find(({ id }) => id === focus?.id);
  if (!focus || !now) return null;
  const close = closestTo(state, focus);
  const other = close && objectOf(state, close.id);
  return (
    <dl className="card numbers" aria-label={text("numbers")}>
      <dt className="whose">{objectName(focus)}</dt>
      <Value what="altitude" value={text("metres", { value: now.altitude.toFixed(0) })} />
      <Value what="speed" value={`${(now.speed * KMH).toFixed(0)} ${text("kmh")}`} />
      {close && other && <Value what="distance" value={apart(close.distance)} whom={objectName(other)} />}
    </dl>
  );
}

interface ValueProps {
  readonly what: "altitude" | "speed" | "distance";
  readonly value: string;
  readonly whom?: string; // до кого ця відстань
}

function Value({ what, value, whom }: ValueProps) {
  return (
    <div>
      <dt>{text(what)}</dt>
      <dd className="number">{value}</dd>
      {whom && <dd className="muted">{whom}</dd>}
    </div>
  );
}

/** Хто найважливіший поруч: той, із ким загроза, інакше найближчий апарат. */
export function closestTo({ threats, frame }: Pick<PageState, "threats" | "frame">, { id }: Pick<Aircraft, "id">) {
  const threat = threats.find(({ one, other }) => one === id || other === id);
  // Те саме число, що й на панелі рішення: загрози програма рахує рідше, ніж рухає апарати
  if (threat) return { id: threat.one === id ? threat.other : threat.one, distance: threat.now.distance };
  const own = frame?.aircraft.find((one) => one.id === id);
  if (!frame || !own) return null;
  const others = frame.aircraft
    .filter((one) => one !== own)
    .map((one) => ({ id: one.id, distance: Math.hypot(one.x - own.x, one.y - own.y, one.altitude - own.altitude) }));
  return others.toSorted((one, other) => one.distance - other.distance)[0] ?? null;
}
