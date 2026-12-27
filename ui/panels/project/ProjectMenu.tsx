import { useEffect } from "react";
import { usePageState, useStore } from "../../state";
import { text } from "../../texts";
import { Button } from "../../theme";
import { Popup } from "../Popup";

/** Нова сцена, відкрити й зберегти. Назва файлу стоїть у заголовку вікна. */
export function ProjectMenu() {
  const store = useStore();
  const { project, scene } = usePageState();
  const name = `${project?.name ?? text("unnamed")}${scene?.unsaved ? " *" : ""}`;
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
          </>
        );
      }}
    </Popup>
  );
}
