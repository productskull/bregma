import type { ComponentType } from "react";
import { StatusCard } from "./StatusCard";
import { TasksOverview } from "./TasksOverview";
import { ToolCards } from "./ToolCards";
import { WeekCard } from "./WeekCard";
import { WikiCard } from "./WikiCard";

/** The Home cards, in the order they show. */
export const cards: { id: string; component: ComponentType }[] = [
  { id: "status", component: StatusCard },
  { id: "tasks-overview", component: TasksOverview },
  { id: "week", component: WeekCard },
  { id: "wiki", component: WikiCard },
  { id: "tools", component: ToolCards },
];
