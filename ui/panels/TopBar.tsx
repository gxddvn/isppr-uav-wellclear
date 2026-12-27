import { type Scene, usePageState, useStore } from "../state";
import { text } from "../texts";
import { Button, LevelMark } from "../theme";
import { Cities } from "./cities/Cities";
import { ModeSwitch } from "./ModeSwitch";
import { ProjectMenu } from "./project/ProjectMenu";
import { Settings } from "./settings/Settings";

/** Що відкрито, де літаємо, редактор чи політ, чи все спокійно, вигляд і налаштування. */
export function TopBar({ scene: { scenario } }: { scene: Scene }) {
  const { threats, mode } = usePageState();
  const level = threats[0]?.level ?? "calm"; // найгірша загроза завжди перша
  return (
    <header className="card top-bar">
      <ProjectMenu />
      <Cities city={scenario.city} />
      <ModeSwitch />
      {mode === "fly" && (
        <LevelMark level={level} filled={level !== "calm"}>
          {text(level)}
        </LevelMark>
      )}
      <div className="tools">
        <ThemeButton />
        <Settings />
      </div>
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
