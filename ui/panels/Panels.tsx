// Де що стоїть: рядок угорі, порада праворуч, профіль висоти внизу. Решту вікна лишаємо сцені.

import { type ReactNode, useLayoutEffect, useRef } from "react";
import { trouble, usePageState, useStore } from "../state";
import { type TextKey, text } from "../texts";
import { CameraButtons } from "./CameraButtons";
import { EventStrip } from "./EventStrip";
import { Palette } from "./editor/Palette";
import { Properties } from "./editor/Properties";
import { useKeys } from "./keys";
import "./panels.css";
import { Profile } from "./profile/Profile";
import { Unsaved } from "./project/Unsaved";

// У браузері на ту саму біду порада інша
const ONLINE: { readonly [problem: string]: TextKey } = {
  no_graphics: "no_graphics_here",
  cannot_read: "no_flight_here",
};

interface PanelsProps {
  readonly bar: ReactNode; // рядок угорі
  readonly notice: ReactNode; // що зараз із картою міста
  readonly children: ReactNode; // праворуч, коли дивимось на політ
}

export function Panels({ bar, notice, children }: PanelsProps) {
  const box = useCovering();
  useKeys();
  const state = usePageState();
  const { scene, frame, mode } = state;
  if (!scene || !frame) return null;
  const wrong = trouble(state);
  const editing = mode === "edit";
  return (
    <div className="panels" ref={box}>
      {editing && (
        <div className="left" data-covers="left">
          <Palette />
        </div>
      )}
      <div className="corner">
        <div className="top" data-covers="top">
          {bar}
          {!editing && <EventStrip />}
        </div>
        {wrong && (
          <p className="card message problem" role="alert">
            {text((state.watching && ONLINE[wrong]) || wrong)}
          </p>
        )}
        {notice}
        <CameraButtons />
      </div>
      <div className="aside" data-covers="right">
        {editing ? <Properties /> : children}
      </div>
      <div className="below" data-covers="bottom">
        <Profile frame={frame} />
      </div>
      <Unsaved />
    </div>
  );
}

/** Каже сцені, скільки місця закрили панелі: камера дивиться на середину решти. */
function useCovering() {
  const store = useStore();
  const box = useRef<HTMLDivElement>(null);
  const { frame, mode } = usePageState();
  const shown = frame !== null && mode; // у редакторі панелі інші, міряємо знову
  useLayoutEffect(() => {
    const parts = shown ? [...(box.current?.querySelectorAll("[data-covers]") ?? [])] : [];
    const measure = () => {
      const island = box.current?.querySelector(".camera")?.getBoundingClientRect() ?? null;
      const covered = { left: 0, top: 0, right: 0, bottom: 0, island };
      for (const part of parts) {
        const { top, bottom, left, right, width } = part.getBoundingClientRect();
        if (!width) continue;
        const side = part.getAttribute("data-covers");
        if (side === "top") covered.top = bottom;
        if (side === "left") covered.left = right;
        if (side === "right") covered.right = innerWidth - left;
        if (side === "bottom") covered.bottom = innerHeight - top;
      }
      store.cover(covered);
    };
    const watch = new ResizeObserver(measure);
    for (const part of [document.documentElement, ...parts]) watch.observe(part);
    return () => watch.disconnect();
  }, [store, shown]);
  return box;
}
