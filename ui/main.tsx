import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { connect } from "./link";
import { FlightPanel } from "./panels/FlightPanel";
import { Scene } from "./scene";
import { Store, StoreContext } from "./state";
import { applyColors } from "./theme";
import "./theme/page.css";

const store = new Store();
applyColors(document.documentElement);
createRoot(document.getElementById("page") as HTMLElement).render(
  <StrictMode>
    <StoreContext value={store}>
      <Scene />
      <FlightPanel />
    </StoreContext>
  </StrictMode>,
);
await store.open(await connect(store.receive));
