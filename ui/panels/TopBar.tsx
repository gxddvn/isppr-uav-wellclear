import { type Scene, usePageState } from "../state";
import { text } from "../texts";
import { LevelMark } from "../theme";
import { CameraButtons } from "./CameraButtons";
import { Settings } from "./settings/Settings";

/** Де літаємо, чи все спокійно, кнопки камери й налаштування. */
export function TopBar({ scene: { scenario } }: { scene: Scene }) {
  const { threats } = usePageState();
  const level = threats[0]?.level ?? "calm"; // найгірша загроза завжди перша
  return (
    <header className="card top-bar">
      <h1>{scenario.city?.name ?? text("no_city")}</h1>
      <LevelMark level={level} filled={level !== "calm"}>
        {text(level)}
      </LevelMark>
      <CameraButtons />
      <Settings />
    </header>
  );
}
