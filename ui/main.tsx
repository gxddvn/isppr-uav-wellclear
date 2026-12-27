import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { connect } from "./link";
import { Decision } from "./panels/decision/Decision";
import { Panels } from "./panels/Panels";
import { Scene } from "./scene";
import { Store, StoreContext } from "./state";
import { applyTheme, fontsLoaded } from "./theme";

const store = new Store();
applyTheme(document.documentElement, "light");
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
