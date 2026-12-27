import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { connect } from "./link";
import { Decision } from "./panels/decision/Decision";
import { Panels } from "./panels/Panels";
import { Scene } from "./scene";
import { Store, StoreContext } from "./state";
import { speak } from "./texts";
import { applyTheme, fontsLoaded } from "./theme";

const store = new Store();
// Раніше за React: коли він почне малювати, слова й кольори вже нові
store.subscribe(() => {
  const { settings } = store.state();
  if (!settings) return;
  speak(settings.language);
  applyTheme(document.documentElement, settings.theme);
  document.documentElement.lang = settings.language;
});
applyTheme(document.documentElement, "light"); // доки програма не сказала, яка тема вибрана
await fontsLoaded();
createRoot(document.getElementById("page") as HTMLElement).render(
  <StrictMode>
    <StoreContext value={store}>
      <Scene />
      <Panels>
        <Decision />
      </Panels>
    </StoreContext>
  </StrictMode>,
);
await store.open(await connect(store.receive));
