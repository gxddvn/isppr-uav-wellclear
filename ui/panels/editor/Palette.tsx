import type { PointerEvent } from "react";
import { LISTED, type Thing, usePageState, useStore } from "../../state";
import { text } from "../../texts";
import "./editor.css";

/** Список моделей. Тягни на карту або клацни модель, а потім місце. З клавіатури Enter ставить посеред екрана. */
export function Palette() {
  const store = useStore();
  const { carried, pictures } = usePageState();
  const take = (kind: Thing) => (event: PointerEvent<HTMLButtonElement>) => {
    if (event.button !== 0) return;
    const tile = event.currentTarget;
    if (tile.hasPointerCapture(event.pointerId)) tile.releasePointerCapture(event.pointerId); // палець, інакше сцена його не почує
    store.carry(kind, true);
    const release = ({ target }: Event) => {
      if (tile.contains(target as Node)) store.carry(kind);
      else if (!(target instanceof HTMLCanvasElement)) store.carry(null); // відпустили над панеллю, а не над картою
    };
    window.addEventListener("pointerup", release, { once: true });
  };
  return (
    <section className="card palette" aria-label={text("models")}>
      <h2>{text("drag_to_map")}</h2>
      <div className="models">
        {LISTED.map((kind) => (
          <button
            key={kind}
            type="button"
            className="model"
            data-kind={kind}
            aria-pressed={carried?.kind === kind}
            onPointerDown={take(kind)}
            onClick={({ detail }) => detail || store.putInMiddle(kind)}
          >
            {pictures[kind] ? <img src={pictures[kind]} alt="" draggable={false} /> : <span className="no-picture" />}
            {text(kind)}
          </button>
        ))}
      </div>
    </section>
  );
}
