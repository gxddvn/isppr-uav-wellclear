import { usePageState } from "../state";
import { Cities } from "./cities/Cities";
import { LevelNow } from "./LevelNow";
import { ModeSwitch } from "./ModeSwitch";
import { ProjectMenu } from "./project/ProjectMenu";
import { Settings } from "./settings/Settings";
import { ThemeButton } from "./ThemeButton";

/** Що відкрито, де літаємо, редактор чи політ, чи все спокійно, вигляд і налаштування. */
export function TopBar() {
  const { scene, mode } = usePageState();
  return (
    <header className="card top-bar">
      <ProjectMenu />
      <Cities city={scene?.scenario.city ?? null} />
      <ModeSwitch />
      {mode === "fly" && <LevelNow />}
      <div className="tools">
        <ThemeButton />
        <Settings />
      </div>
    </header>
  );
}
