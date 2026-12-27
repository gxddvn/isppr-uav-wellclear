import { useEffect } from "react";
import { DEMOS, usePageState, useStore } from "../../state";
import { text } from "../../texts";
import { Button } from "../../theme";
import { Popup } from "../Popup";

/** Нова сцена, відкрити, зберегти й готові сценарії. Назва файлу стоїть у заголовку вікна. */
export function ProjectMenu() {
  const store = useStore();
  const { project, scene } = usePageState();
  const own = project?.demo ? text(`demo_${project.demo}`) : text("unnamed");
  const name = `${project?.name ?? own}${scene?.unsaved ? " *" : ""}`;
  useEffect(() => {
    document.title = `${name} — Omyn`;
  }, [name]);
  return (
    <Popup icon="scene" hint={text("scene_menu")} className="menu" from="left">
      {(close) => {
        const act = (done: () => void) => () => {
          close();
          done();
        };
        return (
          <>
            <p className="muted project-name">{name}</p>
            <Button onClick={act(() => store.leave({ type: "new_scene" }))}>{text("new_scene")}</Button>
            <Button onClick={act(() => store.leave({ type: "open_file" }))}>{text("open_file")}</Button>
            <Button onClick={act(() => store.send({ type: "save_file" }))}>{text("save_file")}</Button>
            <Button onClick={act(() => store.send({ type: "save_file", elsewhere: true }))}>
              {text("save_elsewhere")}
            </Button>
            <p className="muted menu-title">{text("demos")}</p>
            {DEMOS.map((demo) => (
              <Button key={demo} onClick={act(() => store.leave({ type: "open_demo", demo }))}>
                {text(`demo_${demo}`)}
              </Button>
            ))}
          </>
        );
      }}
    </Popup>
  );
}
