import { createContext, useContext, useSyncExternalStore } from "react";
import { type PageState, Store } from "./store";

export const StoreContext = createContext(new Store());

export function useStore(): Store {
  return useContext(StoreContext);
}

export function usePageState(): PageState {
  const store = useStore();
  return useSyncExternalStore(store.subscribe, store.state);
}

export type { Aircraft, AircraftNow, Kind, Obstacle, Scene, State } from "../link";
export { type PageState, Store };
