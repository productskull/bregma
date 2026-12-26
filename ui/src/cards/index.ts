import type { ComponentType } from "react";
import { StatusCard } from "./StatusCard";
import { TasksOverview } from "./TasksOverview";
import { ToolCards } from "./ToolCards";
import { WikiCard } from "./WikiCard";

/** The Home cards, in the order they show. */
export const cards: { id: string; component: ComponentType }[] = [
  { id: "status", component: StatusCard },
  { id: "tasks-overview", component: TasksOverview },
  { id: "wiki", component: WikiCard },
  { id: "tools", component: ToolCards },
];
