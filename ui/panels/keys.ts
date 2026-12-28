// Клавіші. Дивимося на місце клавіші, а не на літеру: в українській розкладці на місці Z стоїть «я».

import { useEffect } from "react";
import { type Store, useStore } from "../state";

const FILES = ["KeyS", "KeyO", "KeyN"]; // зберегти, відкрити, нова сцена: діють і тоді, коли пишуть у полі
const TYPED = "input:not([type=radio], [type=checkbox], [type=range]), textarea, select";

export function useKeys(): void {
  const store = useStore();
  useEffect(() => {
    let byTab = false; // кнопку вибрали клавішею Tab, а не мишею: тоді пробіл і Enter натискають саме її
    const point = () => {
      byTab = false;
    };
    const press = (key: KeyboardEvent) => {
      if (key.code === "Tab") byTab = true;
      if (store.state().asking) return;
      const command = key.metaKey || key.ctrlKey;
      if (command && store.state().watching) return; // правити нема чого: ці клавіші лишаємо браузеру
      const field = (key.target as Element | null)?.closest?.<HTMLElement>(TYPED);
      if (field && !(command && FILES.includes(key.code))) return; // тут пишуть, а не керують
      const does = command ? withCommand(store, key) : alone(store, key, byTab);
      if (!does) return;
      key.preventDefault();
      if (key.repeat) return;
      field?.blur(); // спершу вписане стає числом сцени
      does();
    };
    window.addEventListener("keydown", press);
    window.addEventListener("pointerdown", point, true);
    return () => {
      window.removeEventListener("keydown", press);
      window.removeEventListener("pointerdown", point, true);
    };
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

function alone(store: Store, { code, target }: KeyboardEvent, byTab: boolean): Doing {
  const { selected, point, adding, mode, carried, frame, scene } = store.state();
  const onButton = byTab && (target as Element | null)?.matches?.("button, input");
  switch (code) {
    case "Space": {
      if (onButton) return null;
      if (!scene?.scenario.aircraft.length) return null;
      return () => store.send({ type: frame?.state === "flying" ? "pause" : "start" });
    }
    case "Delete":
    case "Backspace":
      if (!selected || mode !== "edit") return null;
      return point ? () => store.removePoint(point) : () => store.send({ type: "remove", id: selected });
    case "Enter":
      return adding && !onButton ? () => store.addPoints(false) : null;
    case "Escape":
      if (adding) return () => store.addPoints(false);
      return carried ? () => store.carry(null) : selected ? () => store.select(null) : null;
    default:
      return null;
  }
}
