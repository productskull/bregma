import { createContext, useContext } from "react";
import type { Bootstrap, Theme } from "../api/types";

export interface AppState {
  boot: Bootstrap;
  /** What the person chose, which may be ahead of what is saved. */
  theme: Theme;
  themeError: string | null;
  changeTheme: (patch: Partial<Theme>) => void;
}

export const AppContext = createContext<AppState | null>(null);

export function useApp(): AppState {
  const state = useContext(AppContext);
  if (!state) throw new Error("useApp needs AppContext");
  return state;
}
