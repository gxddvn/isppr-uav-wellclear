import { LevelNow } from "../panels/LevelNow";
import { ThemeButton } from "../panels/ThemeButton";
import { usePageState } from "../state";
import { text } from "../texts";

/** Який це сценарій, чи все спокійно і вигляд карти. */
export function Bar() {
  const demo = usePageState().project?.demo;
  return (
    <header className="card top-bar">
      {demo && <strong className="demo">{text(`demo_${demo}`)}</strong>}
      <LevelNow />
      <div className="tools">
        <ThemeButton />
      </div>
    </header>
  );
}
