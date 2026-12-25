import type { ComponentType } from "react";
import { TasksOverview } from "./TasksOverview";

/** The Home cards, in the order they show. */
export const cards: { id: string; component: ComponentType }[] = [
  { id: "tasks-overview", component: TasksOverview },
];
