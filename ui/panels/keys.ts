// Клавіші. Дивимося на місце клавіші, а не на літеру: в українській розкладці на місці Z стоїть «я».

import { useEffect } from "react";
import { type Store, useStore } from "../state";

const TYPED = "input:not([type=radio], [type=checkbox], [type=range]), textarea, select";

export function useKeys(): void {
  const store = useStore();
  useEffect(() => {
    const press = (key: KeyboardEvent) => {
      if (store.state().asking || (key.target as Element | null)?.closest?.(TYPED)) return; // тут пишуть, а не керують
      const does = key.metaKey || key.ctrlKey ? withCommand(store, key) : alone(store, key);
      if (!does) return;
      key.preventDefault();
      if (!key.repeat) does();
    };
    window.addEventListener("keydown", press);
    return () => window.removeEventListener("keydown", press);
  }, [store]);
}

type Doing = (() => void) | null;

function withCommand(store: Store, { code, shiftKey, altKey }: KeyboardEvent): Doing {
  if (altKey) return null;
  const { selected, mode } = store.state();
  switch (code) {
    case "KeyZ":
      return () => store.send({ type: shiftKey ? "redo" : "undo" });
    case "KeyY":
      return () => store.send({ type: "redo" });
    case "KeyS":
      return () => store.send({ type: "save_file", elsewhere: shiftKey });
    case "KeyO":
      return () => store.leave({ type: "open_file" });
    case "KeyN":
      return () => store.leave({ type: "new_scene" });
    case "KeyD":
      return selected && mode === "edit" ? () => store.copy(selected) : null;
    default:
      return null;
  }
}

function alone(store: Store, { code, target }: KeyboardEvent): Doing {
  const { selected, point, adding, mode, carried, frame, scene } = store.state();
  switch (code) {
    case "Space": {
      // Кнопку, на яку перейшли клавішею Tab, пробіл натискає сам
      if ((target as Element | null)?.matches?.(":focus-visible")) return null;
      if (!scene?.scenario.aircraft.length) return null;
      return () => store.send({ type: frame?.state === "flying" ? "pause" : "start" });
    }
    case "Delete":
    case "Backspace":
      if (!selected || mode !== "edit") return null;
      return point ? () => store.removePoint(point) : () => store.send({ type: "remove", id: selected });
    case "Enter":
      return adding && !(target as Element | null)?.matches?.("button") ? () => store.addPoints(false) : null;
    case "Escape":
      if (adding) return () => store.addPoints(false);
      return carried ? () => store.carry(null) : selected ? () => store.select(null) : null;
    default:
      return null;
  }
}
