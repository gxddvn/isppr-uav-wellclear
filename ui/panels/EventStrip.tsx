import { useState } from "react";
import { type Event, objectOf, type PageState, usePageState, useStore } from "../state";
import { clock, maneuverName, objectName, text } from "../texts";
import { Button, Icon, type IconName } from "../theme";

/**
 * Що сталося в польоті: остання подія в рядку, решта — за стрілкою. Натиснути на подію — повернутися до тієї миті.
 * У записаному польоті перемотки немає, там це просто рядки.
 */
export function EventStrip() {
  const state = usePageState();
  const [open, setOpen] = useState(false);
  const events = state.events.map((event, number) => ({ ...event, number })).toReversed();
  const [last] = events;
  if (!last) return null;
  return (
    <section className="card events" aria-label={text("events")}>
      <div className="last">
        <Row event={last} state={state} />
        <Button
          look="quiet"
          icon={open ? "up" : "down"}
          hint={text(open ? "fewer_events" : "all_events")}
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        />
      </div>
      {open && (
        <ol className="card">
          {events.map((event) => (
            <li key={event.number}>
              <Row event={event} state={state} />
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

function Row({ event, state }: { event: Event; state: PageState }) {
  const store = useStore();
  // Записано цілі секунди: беремо найближчу після події, інакше самої події ще не буде
  const moment = Math.min(Math.ceil(event.time), state.frame?.till ?? event.time);
  const words = (
    <>
      <span className="number">{clock(event.time)}</span>
      <Icon name={iconOf(event)} />
      <span>
        {wordsOf(event, state)}
        {event.by && <small>, {text(event.by === "program" ? "by_program" : "by_operator")}</small>}
      </span>
    </>
  );
  const className = `event ${event.level ?? ""}`;
  const level = event.level && text(event.level);
  if (state.watching)
    return (
      <p className={className} title={level ?? undefined}>
        {words}
      </p>
    );
  return (
    <button
      type="button"
      className={className}
      title={level ? `${level}. ${text("event_hint")}` : text("event_hint")}
      onClick={() => store.send({ type: "rewind", time: moment })}
    >
      {words}
    </button>
  );
}

function iconOf({ code, level, maneuver }: Event): IconName {
  if (code === "threat") return level ?? "warning";
  if (code === "maneuver") return maneuver?.action ?? "keep";
  return ({ clear: "calm", return: "back", decline: "close" } as const)[code];
}

function wordsOf({ code, one, other, maneuver }: Event, state: PageState): string {
  const name = (id: string | null) => {
    const found = objectOf(state, id);
    return found ? objectName(found) : "";
  };
  return text(`event_${code}`, {
    one: name(one),
    other: name(other),
    maneuver: maneuver ? maneuverName(maneuver).toLocaleLowerCase() : "",
  });
}
