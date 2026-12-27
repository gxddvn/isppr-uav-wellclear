import { usePageState, useStore } from "../state";
import { text } from "../texts";
import { Segments } from "../theme";

/** Редактор або політ. У редакторі політ зупиняється: правити можна лише те, що стоїть. */
export function ModeSwitch() {
  const store = useStore();
  const { mode } = usePageState();
  return (
    <Segments
      name="mode"
      label={text("page_mode")}
      value={mode}
      options={[
        ["edit", text("edit")],
        ["fly", text("fly")],
      ]}
      onChange={(chosen) => store.show(chosen)}
    />
  );
}
