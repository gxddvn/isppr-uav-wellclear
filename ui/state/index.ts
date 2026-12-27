import { createContext, useContext, useSyncExternalStore } from "react";
import { type CameraMode, type CameraWish, type Covered, type PageMode, type PageState, Store } from "./store";

export const StoreContext = createContext(new Store());

export function useStore(): Store {
  return useContext(StoreContext);
}

export function usePageState(): PageState {
  const store = useStore();
  return useSyncExternalStore(store.subscribe, store.state, store.state);
}

export type {
  Aircraft,
  AircraftNow,
  Event,
  Frame,
  Kind,
  Level,
  Obstacle,
  Option,
  ReadyCity,
  Reason,
  Reply,
  Route,
  Scene,
  SettingsNow,
  State,
  Suggestion,
  Threat,
} from "../link";
export { FORECAST_S, HIGHEST, NEW_ALTITUDE, NEW_SIZE, RATES, SAFE, WIDEST } from "../link";
export { concernOf, declinedOf, focusOf, maneuverOf, objectOf } from "./focus";
export { isAircraft, LISTED, type Thing } from "./things";
export { type CameraMode, type CameraWish, type Covered, type PageMode, type PageState, Store };
