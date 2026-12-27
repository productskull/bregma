// What a change, a drop or a new task does. Pure.
import type { Filters, Group, Priority, Status, Task, TaskFields } from "../api/taskTypes";
import { isClose, isFinished, whenOf } from "./logic";

/** The priority a task is shown with: a close date lifts Backlog. */
export function withShown<T extends Task>(task: T, today: string): T {
  const lifted = !isFinished(task) && task.priority === "backlog" && isClose(whenOf(task), today);
  return {
    ...task,
    shown_priority: lifted ? "prioritized" : task.priority,
    lifted_by: lifted ? (isClose(task.due, today) ? "due" : "scheduled") : null,
  };
}

/** A task as it will be after `set`, to show at once. */
export function applySet<T extends Task>(task: T, set: TaskFields, today: string): T {
  const next = { ...task };
  if (set.title !== undefined) next.title = set.title;
  if (set.status !== undefined) {
    next.status = set.status;
    next.status_raw = null;
  }
  if (set.priority !== undefined) {
    next.priority = set.priority;
    next.priority_raw = null;
  }
  if (set.scheduled !== undefined) {
    next.scheduled = set.scheduled;
    next.scheduled_raw = null;
  }
  if (set.due !== undefined) {
    next.due = set.due;
    next.due_raw = null;
  }
  if (set.project !== undefined) next.project = set.project ?? "";
  if (set.assignee !== undefined) next.assignee = set.assignee ?? [];
  if (set.waiting_on !== undefined) next.waiting_on = set.waiting_on ?? "";
  if (set.tags !== undefined) next.tags = set.tags ?? [];
  return withShown(next, today);
}

/** Backlog would not show: the date keeps the task lifted. Ask for a later date or none. */
export const needsDateChoice = (task: Task, set: TaskFields, today: string) =>
  set.priority === "backlog" &&
  set.due === undefined &&
  set.scheduled === undefined &&
  task.priority !== "untriaged" &&
  isClose(whenOf(task), today);

export interface OrderMove {
  name: string;
  above: string[];
  before: string | null;
}

/** The move that puts a task back where it was seen, or `null` if it was not in the cell. */
export function moveBack(names: string[], name: string): OrderMove | null {
  const at = names.indexOf(name);
  return at < 0 ? null : { name, above: names.slice(0, at), before: names[at + 1] ?? null };
}

/** Places after a move, the way the server does it. */
export function applyOrder(tasks: Task[], { name, above, before }: OrderMove): Task[] {
  const order = tasks
    .filter((task) => task.place !== null)
    .sort((a, b) => a.place! - b.place!)
    .map((task) => task.name);
  for (const other of above) if (!order.includes(other)) order.push(other);
  const rest = order.filter((other) => other !== name);
  const after = above.filter((other) => other !== name).at(-1);
  const at = after ? rest.indexOf(after) + 1 : before ? rest.indexOf(before) : rest.length;
  rest.splice(at < 0 ? rest.length : at, 0, name);
  return tasks.map((task) => {
    const place = rest.indexOf(task.name);
    return { ...task, place: place < 0 ? null : place };
  });
}

/** Where a dragged task lands among the names of the group it is dropped in. */
export function dropPosition(names: string[], name: string, over: string | null) {
  const from = names.indexOf(name);
  const to = over === null ? -1 : names.indexOf(over);
  const rest = names.filter((other) => other !== name);
  let at = rest.length;
  if (over === name) at = from;
  else if (to >= 0) at = rest.indexOf(over!) + (from >= 0 && from < to ? 1 : 0);
  return { above: rest.slice(0, at), before: rest[at] ?? null, moved: from < 0 || at !== from };
}

/** A cell of a list or board: the group, and on the board also the column. */
export interface Cell {
  group: string;
  column: Status | null;
}

function groupSet(task: Task, group: Group, from: string, to: string): TaskFields | null {
  if (group === "priority") {
    return to === "untriaged" ? null : { priority: to as Priority };
  }
  if (group === "status") return { status: to as Status };
  if (group === "project") return { project: to || null };
  if (group === "person") {
    const others = task.assignee.filter((p) => p !== from && p !== to);
    return { assignee: to ? [...others, to] : null };
  }
  if (group === "tag") {
    const others = task.tags.filter((tag) => tag !== from && tag !== to);
    const tags = to ? [...others, to] : others;
    return { tags: tags.length ? tags : null };
  }
  return null;
}

export interface Drop {
  set: TaskFields;
  order: OrderMove | null;
  /** Puts the order back, for Undo. */
  back: OrderMove | null;
  /** The drop means an order, but the list is not in the person's own. */
  unsorted: boolean;
}

/** What dropping a task does, or `null` when nothing happens. */
export function dropResult(args: {
  task: Task;
  group: Group;
  from: Cell;
  to: Cell;
  /** The names shown in the target cell, from the top. */
  names: string[];
  over: string | null;
  ownOrder: boolean;
}): Drop | null {
  const { task, group, from, to, names, over, ownOrder } = args;
  let set: TaskFields = {};
  if (from.group !== to.group) {
    const change = groupSet(task, group, from.group, to.group);
    if (!change) return null;
    set = change;
  }
  if (to.column !== null && from.column !== to.column) set.status = to.column;
  const changes = Object.keys(set).length > 0;
  const position = dropPosition(names, task.name, over);
  const finishing = set.status === "done" || set.status === "dropped";
  const wanted =
    !finishing && position.moved && (position.above.length > 0 || position.before !== null);
  if (!changes && !position.moved) return null;
  const order =
    wanted && ownOrder
      ? { name: task.name, above: position.above, before: position.before }
      : null;
  const back = order && !changes ? moveBack(names, task.name) : null;
  return { set, order, back, unsorted: wanted && !ownOrder && !changes };
}

/** The fields a new task takes from what the screen filters by. */
export function inherited(filters: Filters): TaskFields {
  const fields: TaskFields = {};
  const first = <T extends string>(values: T[]) => values.find((value) => value !== "");
  const priority = filters.priority.find((value) => value !== "untriaged");
  const raised = filters.focus !== null;
  fields.priority = priority ?? (raised ? "prioritized" : "backlog");
  const status = filters.status.find((value) => value !== "done" && value !== "dropped");
  if (status && status !== "open") fields.status = status;
  const project = first(filters.project);
  if (project) fields.project = project;
  const person = first(filters.person);
  if (person) fields.assignee = [person];
  const waiting = first(filters.waiting_on);
  if (waiting) fields.waiting_on = waiting;
  const tag = first(filters.tag);
  if (tag) fields.tags = [tag];
  return fields;
}
