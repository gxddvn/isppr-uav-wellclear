import { type Scene, usePageState, useStore } from "../state";
import { cityName, text } from "../texts";
import { Button, LevelMark } from "../theme";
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
      <ThemeButton />
      <Settings />
    </header>
  );
}

/** Світла карта або синя, як креслення: міняються і карта, і панелі. */
function ThemeButton() {
  const store = useStore();
  const { settings } = usePageState();
  const blue = settings?.theme === "blue";
  return (
    <Button
      look="quiet"
      icon="layers"
      hint={text(blue ? "to_light" : "to_blue")}
      onClick={() => store.send({ type: "change_settings", theme: blue ? "light" : "blue" })}
    />
  );
}
