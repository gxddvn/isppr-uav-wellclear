import { createContext, useContext, useSyncExternalStore } from "react";
import {
  type CameraMode,
  type CameraWish,
  type Covered,
  type MapNow,
  type PageMode,
  type PageState,
  Store,
  trouble,
} from "./store";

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
  Download,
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
  Waypoint,
} from "../link";
export { CANNOT_HOVER, DEMOS, FORECAST_S, HIGHEST, NEW_ALTITUDE, NEW_SIZE, RATES, SAFE, WIDEST } from "../link";
export { concernOf, declinedOf, focusOf, maneuverOf, objectOf } from "./focus";
export { changed, changing, inserted, type PointChange, type Stop, stopsOf } from "./route";
export { snapped } from "./snap";
export { isAircraft, LISTED, type Thing } from "./things";
export { type CameraMode, type CameraWish, type Covered, type MapNow, type PageMode, type PageState, Store, trouble };
