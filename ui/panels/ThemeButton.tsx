import { usePageState, useStore } from "../state";
import { text } from "../texts";
import { Button } from "../theme";

/** Світла карта або синя, як креслення: міняються і карта, і панелі. */
export function ThemeButton() {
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
