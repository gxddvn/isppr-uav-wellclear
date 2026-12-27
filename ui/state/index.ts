import { createContext, useContext, useSyncExternalStore } from "react";
import { type CameraMode, type CameraWish, type Covered, type PageState, Store } from "./store";

export const StoreContext = createContext(new Store());

export function useStore(): Store {
  return useContext(StoreContext);
}

export function usePageState(): PageState {
  const store = useStore();
  return useSyncExternalStore(store.subscribe, store.state);
}

export type {
  Aircraft,
  AircraftNow,
  Event,
  Frame,
  Kind,
  Level,
  Obstacle,
  Route,
  Scene,
  State,
  Suggestion,
  Threat,
} from "../link";
export { FORECAST_S, RATES, SAFE } from "../link";
export { focusOf, objectOf } from "./focus";
export { type CameraMode, type CameraWish, type Covered, type PageState, Store };
