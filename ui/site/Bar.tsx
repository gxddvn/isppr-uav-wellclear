import { LevelNow } from "../panels/LevelNow";
import { Popup } from "../panels/Popup";
import { ThemeButton } from "../panels/ThemeButton";
import { DEMOS, usePageState, useStore } from "../state";
import { text } from "../texts";
import { Button } from "../theme";

/** Який із п'яти сценаріїв показуємо, чи все спокійно і вигляд карти. */
export function Bar() {
  return (
    <header className="card top-bar">
      <Flights />
      <LevelNow />
      <div className="tools">
        <ThemeButton />
      </div>
    </header>
  );
}

/** Вибраний сценарій завжди починається спочатку, навіть той самий. */
function Flights() {
  const store = useStore();
  const now = usePageState().project?.demo;
  return (
    <Popup icon="scene" hint={text("demos")} label={now ? text(`demo_${now}`) : ""} className="menu" from="left">
      {(close) =>
        DEMOS.map((demo) => (
          <Button
            key={demo}
            aria-current={demo === now}
            onClick={() => {
              close();
              store.send({ type: "open_demo", demo });
            }}
          >
            {text(`demo_${demo}`)}
          </Button>
        ))
      }
    </Popup>
  );
}
