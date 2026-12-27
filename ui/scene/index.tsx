import { useEffect, useRef } from "react";
import { usePageState, useStore } from "../state";
import type { Memory } from "./camera";
import "./scene.css";
import { SceneView } from "./view";

/** Чи є на цьому комп'ютері 3D-графіка: без драйвера відеокарти або у віртуальній машині її може не бути. */
function canDraw(): boolean {
  return document.createElement("canvas").getContext("webgl2") !== null;
}

/** Слова й кольори сцена бере один раз, тому з іншою мовою її створюємо заново. Камера лишається, де була. */
export function Scene() {
  const container = useRef<HTMLDivElement>(null);
  const memory = useRef<Memory | null>(null);
  const store = useStore();
  const { settings } = usePageState();
  const look = settings && `${settings.language} ${settings.theme}`;
  useEffect(() => {
    if (!container.current || !look) return;
    try {
      const view = new SceneView(container.current, store, memory.current);
      return () => {
        memory.current = view.dispose();
      };
    } catch (error) {
      if (canDraw()) throw error;
      store.cannotDraw();
    }
  }, [store, look]);
  return <div className="scene" ref={container} />;
}
