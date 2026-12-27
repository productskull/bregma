import { createContext, useContext } from "react";
import type { View } from "../api/taskTypes";
import type { Act } from "./useActions";
import type { Briefs } from "./useBriefs";
import type { TaskStore } from "./useTasks";

/** What a row or card needs, without passing it through every level. */
export interface PageState {
  screen: View;
  today: string;
  /** A day to work on it and a day it is due, or one date for both. */
  twoDates: boolean;
  projects: string[];
  people: string[];
  tags: string[];
  store: TaskStore;
  briefs: Briefs;
  act: Act;
  openName: string | null;
  open: (name: string) => void;
  /** Dragging is replaced by More on a narrow screen. */
  narrow: boolean;
}

export const PageContext = createContext<PageState | null>(null);

export function usePage(): PageState {
  const state = useContext(PageContext);
  if (!state) throw new Error("usePage needs PageContext");
  return state;
}
