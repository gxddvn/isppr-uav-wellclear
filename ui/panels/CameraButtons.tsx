import { usePageState, useStore } from "../state";
import { text } from "../texts";
import { Button } from "../theme";

/** Уся сцена, стежити за апаратом, північ угору. */
export function CameraButtons() {
  const store = useStore();
  const { camera, scene } = usePageState();
  if (!scene) return null;
  return (
    <div className="camera card">
      <Button
        look="quiet"
        icon="whole"
        hint={text("look_whole")}
        aria-pressed={camera.mode === "whole"}
        onClick={() => store.look("whole")}
      />
      <Button
        look="quiet"
        icon="follow"
        hint={text("look_follow")}
        aria-pressed={camera.mode === "follow"}
        disabled={!scene.scenario.aircraft.length}
        onClick={() => store.look("follow")}
      />
      <Button
        look="quiet"
        icon="north"
        hint={text("look_north")}
        turn={-camera.course}
        onClick={() => store.look("north")}
      />
    </div>
  );
}
