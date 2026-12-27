import { useEffect, useRef } from "react";
import { useStore } from "../state";
import { SceneView } from "./scene";
import "./scene.css";

export function Scene() {
  const container = useRef<HTMLDivElement>(null);
  const store = useStore();
  useEffect(() => {
    if (!container.current) return;
    const view = new SceneView(container.current, store);
    return () => view.dispose();
  }, [store]);
  return <div className="scene" ref={container} />;
}
