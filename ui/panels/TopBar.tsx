import { type Scene, usePageState } from "../state";
import { cityName, text } from "../texts";
import { LevelMark } from "../theme";
import { CameraButtons } from "./CameraButtons";
import { Settings } from "./settings/Settings";

/** Де літаємо, чи все спокійно, кнопки камери й налаштування. */
export function TopBar({ scene: { scenario } }: { scene: Scene }) {
  const { threats, cities } = usePageState();
  const city = cities.find(({ id }) => id === scenario.city?.id) ?? scenario.city;
  const level = threats[0]?.level ?? "calm"; // найгірша загроза завжди перша
  return (
    <header className="card top-bar">
      <h1>{city ? cityName(city) : text("no_city")}</h1>
      <LevelMark level={level} filled={level !== "calm"}>
        {text(level)}
      </LevelMark>
      <CameraButtons />
      <Settings />
    </header>
  );
}
