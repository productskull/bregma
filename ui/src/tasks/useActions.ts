import { useState } from "react";
import type { Task, TaskFields } from "../api/taskTypes";
import { needsDateChoice, type OrderMove } from "./changes";
import { STATUS_NAMES } from "./logic";
import type { Outcome, TaskStore } from "./useTasks";

export interface Ask {
  kind: "waiting" | "date";
  task: Task;
  set: TaskFields;
  order: OrderMove | null;
  done: (outcome: Outcome) => void;
}

function words(set: TaskFields): string {
  if (set.status === "done") return "Marked done";
  if (set.status === "dropped") return "Dropped";
  if (set.status) return `Moved to ${STATUS_NAMES[set.status]}`;
  return "Saved";
}

/** A change from the page: asks first where a question belongs, then sends it. */
export function useActions(store: TaskStore, today: string) {
  const [ask, setAsk] = useState<Ask | null>(null);

  const run = async (task: Task, set: TaskFields, order: OrderMove | null) => {
    if (Object.keys(set).length === 0) {
      if (order) await store.order(order);
      return { task };
    }
    const sent = store.change(task, { set }, words(set));
    if (order) void store.order(order, null);
    return sent;
  };

  const act = (task: Task, set: TaskFields, order: OrderMove | null = null) => {
    const date = needsDateChoice(task, set, today);
    const waiting = set.status === "waiting" && task.status !== "waiting";
    if (!date && !waiting) return run(task, set, order);
    return new Promise<Outcome>((done) => {
      setAsk({ kind: date ? "date" : "waiting", task, set, order, done });
    });
  };

  const answer = (extra: TaskFields | null) => {
    if (!ask) return;
    setAsk(null);
    if (!extra) return ask.done({ task: null, failed: true });
    void run(ask.task, { ...ask.set, ...extra }, ask.order).then(ask.done);
  };

  return { act, ask, answer };
}

export type Act = ReturnType<typeof useActions>["act"];
