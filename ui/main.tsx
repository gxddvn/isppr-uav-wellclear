import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { connect } from "./link";
import { CameraButtons } from "./panels/CameraButtons";
import { FlightPanel } from "./panels/FlightPanel";
import { Scene } from "./scene";
import { Store, StoreContext } from "./state";
import { applyTheme } from "./theme";

const store = new Store();
// Кнопку для теми додасть UW-SCN-006, доти її видно за адресою з ?theme=blue
applyTheme(document.documentElement, location.search.includes("theme=blue") ? "blue" : "light");
createRoot(document.getElementById("page") as HTMLElement).render(
  <StrictMode>
    <StoreContext value={store}>
      <Scene />
      <FlightPanel />
      <CameraButtons />
    </StoreContext>
  </StrictMode>,
);
await store.open(await connect(store.receive));
