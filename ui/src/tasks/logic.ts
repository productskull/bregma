// What is shown, in which groups and in which order. Pure: no React, no server.
import type { DueFilter, Filters, Group, Priority, Sort, Status, Task, View } from "../api/taskTypes";

export const STATUSES: Status[] = ["open", "in-progress", "waiting", "done", "dropped"];
export const PRIORITIES: Priority[] = ["critical", "prioritized", "backlog", "untriaged"];
export const DUES: DueFilter[] = ["overdue", "today", "7days", "later", "none"];
export const COLUMNS: Status[] = ["open", "in-progress", "waiting", "done"];

export const STATUS_NAMES: Record<Status, string> = {
  open: "To do",
  "in-progress": "In progress",
  waiting: "Waiting",
  done: "Done",
  dropped: "Dropped",
};
export const PRIORITY_NAMES: Record<Priority, string> = {
  critical: "Critical",
  prioritized: "Prioritized",
  backlog: "Backlog",
  untriaged: "Untriaged",
};
export const DUE_NAMES: Record<DueFilter, string> = {
  overdue: "Overdue",
  today: "Today",
  "7days": "7 days",
  later: "Later",
  none: "No date",
};

/** A YYYY-MM-DD day, moved by whole days. Calendar arithmetic, no time zones. */
export function addDays(day: string, days: number): string {
  const date = new Date(`${day}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

/** The Sunday that ends the week of `day`. */
export const weekEnd = (day: string) =>
  addDays(day, (7 - new Date(`${day}T00:00:00Z`).getUTCDay()) % 7);

/** A task due in this many days or less is close. The same number as LIFT_DAYS on the server. */
export const CLOSE_DAYS = 7;

/** The day a task comes up: the earlier of its two dates. */
export const whenOf = (task: Task): string | null =>
  task.scheduled && (!task.due || task.scheduled < task.due) ? task.scheduled : task.due;

/** Overdue, or due today or one of the seven days after: close enough to lift. */
export const isClose = (due: string | null, today: string) =>
  due !== null && due <= addDays(today, CLOSE_DAYS);

export const isFinished = (task: Task) => task.status === "done" || task.status === "dropped";

function matchesDue(due: string | null, wanted: DueFilter, today: string): boolean {
  if (wanted === "none") return due === null;
  if (due === null) return false;
  if (wanted === "overdue") return due < today;
  if (wanted === "today") return due === today;
  if (wanted === "7days") return due >= today && due <= addDays(today, CLOSE_DAYS);
  return due > addDays(today, CLOSE_DAYS);
}

export function inFocus(task: Task, focus: Filters["focus"], today: string): boolean {
  if (focus === null) return true;
  if (focus === "triage") return task.shown_priority === "untriaged";
  const critical = task.shown_priority === "critical";
  const when = whenOf(task);
  if (focus === "today") {
    return critical || task.status === "in-progress" || (when !== null && when <= today);
  }
  // A waiting task belongs to this week by its date, whatever its priority.
  if (task.status === "waiting") {
    return critical || (when !== null && when <= weekEnd(today));
  }
  return critical || task.shown_priority === "prioritized" || task.status === "in-progress";
}

/** An empty list means no filter; an empty text in a list means "has none". */
const oneOf = (wanted: string[], values: string[]) =>
  wanted.length === 0 ||
  (values.length === 0 ? wanted.includes("") : values.some((value) => wanted.includes(value)));

export function matches(task: Task, filters: Filters, today: string): boolean {
  const { text, focus, status, priority, project, person, waiting_on, tag, due } = filters;
  if (
    task.shown_priority === "untriaged" &&
    focus !== "triage" &&
    !priority.includes("untriaged") &&
    !tag.some(Boolean)
  ) {
    return false;
  }
  const needle = text.trim().toLowerCase();
  if (needle) {
    const hay = [task.title, task.project, task.waiting_on, ...task.assignee, ...task.tags, task.name];
    if (!hay.join("\n").toLowerCase().includes(needle)) return false;
  }
  return (
    inFocus(task, focus, today) &&
    (status.length === 0 || status.includes(task.status)) &&
    (priority.length === 0 || priority.includes(task.shown_priority)) &&
    oneOf(project, task.project ? [task.project] : []) &&
    oneOf(person, task.assignee) &&
    oneOf(waiting_on, task.waiting_on ? [task.waiting_on] : []) &&
    oneOf(tag, task.tags) &&
    (due.length === 0 || due.some((wanted) => matchesDue(task.due, wanted, today)))
  );
}

/**
 * The tasks of a screen: the open ones that match, and the finished ones for the board's Done
 * column or when the status filter asks. The focus does not apply to finished tasks.
 */
export function select(view: View, open: Task[], finished: Task[], today: string): Task[] {
  const { filters, layout } = view;
  const asked = filters.status.includes("done") || filters.status.includes("dropped");
  const board = layout === "board" && filters.focus !== "triage";
  const done =
    asked || (board && filters.status.length === 0)
      ? finished.filter((task) => matches(task, { ...filters, focus: null }, today))
      : [];
  return [...open.filter((task) => matches(task, filters, today)), ...done];
}

/** The number on a chip, and for Triage how many of those have a close date. */
export function countView(view: View, open: Task[], today: string) {
  const found = open.filter((task) => matches(task, view.filters, today));
  const due =
    view.filters.focus === "triage" ? found.filter((t) => isClose(whenOf(t), today)).length : 0;
  return { total: found.length, due };
}

const last = <T,>(a: T | null, b: T | null, compare: (a: T, b: T) => number) =>
  a === null ? (b === null ? 0 : 1) : b === null ? -1 : compare(a, b);
const byText = (a: string, b: string) => a.localeCompare(b);
const byTitle = (a: Task, b: Task) => byText(a.title, b.title) || byText(a.name, b.name);
const byDue = (a: Task, b: Task) => last(whenOf(a), whenOf(b), byText) || byTitle(a, b);

export function sortTasks(tasks: Task[], sort: Sort, today: string, triage = false): Task[] {
  const compare: Record<Sort, (a: Task, b: Task) => number> = {
    order: (a, b) => last(a.place, b.place, (x, y) => x - y) || byDue(a, b),
    due: byDue,
    title: byTitle,
    newest: (a, b) => byText(b.name, a.name),
  };
  // In Triage "by date" means: the close dates first, then the newest.
  if (triage && (sort === "due" || sort === "newest")) {
    const close = (t: Task) => (isClose(whenOf(t), today) ? whenOf(t) : null);
    return [...tasks].sort((a, b) => last(close(a), close(b), byText) || compare.newest(a, b));
  }
  return [...tasks].sort(compare[sort]);
}

export interface Bucket {
  /** The value of the group's field; an empty text for "has none". */
  key: string;
  label: string;
  tasks: Task[];
}

/** Overdue is only what had to be done. A day it was planned for that has passed counts as today. */
export function comesUp(task: Task, today: string): DueFilter {
  const when = whenOf(task);
  if (when === null) return "none";
  if (task.due !== null && task.due < today) return "overdue";
  if (when <= today) return "today";
  return isClose(when, today) ? "7days" : "later";
}

const keysOf: Record<Group, (task: Task, today: string) => string[]> = {
  none: () => [""],
  priority: (task) => [task.shown_priority],
  status: (task) => [task.status],
  project: (task) => [task.project],
  person: (task) => (task.assignee.length ? task.assignee : [""]),
  due: (task, today) => [comesUp(task, today)],
  tag: (task) => (task.tags.length ? task.tags : [""]),
};

export function keyLabel(group: Group, key: string): string {
  if (group === "priority") return PRIORITY_NAMES[key as Priority];
  if (group === "status") return STATUS_NAMES[key as Status];
  if (group === "due") return key === "7days" ? "Next 7 days" : DUE_NAMES[key as DueFilter];
  if (group === "project") return key || "No project";
  if (group === "person") return key || "No one";
  if (group === "tag") return key || "No tag";
  return "All";
}

const FIXED: Partial<Record<Group, string[]>> = {
  priority: PRIORITIES,
  status: STATUSES,
  due: DUES,
};

/**
 * Only groups that hold something. A task with several people or tags is in each of theirs.
 * Where the view filters by tags, only those are groups, in the order of the filter.
 */
export function groupTasks(tasks: Task[], group: Group, today: string, tags: string[] = []): Bucket[] {
  const found = new Map<string, Task[]>();
  for (const task of tasks) {
    let own = keysOf[group](task, today);
    if (group === "tag" && tags.length) own = own.filter((key) => tags.includes(key));
    for (const key of own) {
      const list = found.get(key);
      if (list) list.push(task);
      else found.set(key, [task]);
    }
  }
  const fixed = group === "tag" && tags.length ? tags : FIXED[group];
  const keys = fixed
    ? fixed.filter((key) => found.has(key))
    : [...found.keys()].sort((a, b) => (a === "" ? 1 : b === "" ? -1 : byText(a, b)));
  return keys.map((key) => ({ key, label: keyLabel(group, key), tasks: found.get(key)! }));
}

/** The projects, people, names waited on and tags that the files hold. */
export function valuesOf(tasks: Task[], field: "project" | "person" | "waiting_on" | "tag"): string[] {
  const values = tasks.flatMap((task) => {
    if (field === "person") return task.assignee;
    if (field === "tag") return task.tags;
    return [field === "project" ? task.project : task.waiting_on];
  });
  return [...new Set(values.filter(Boolean))].sort(byText);
}

/** Typed tags the way the server writes them. */
export const typedTags = (typed: string): string[] => [
  ...new Set(
    typed
      .split(",")
      .map((tag) => tag.trim().replace(/^#/, "").toLowerCase().split(/\s+/).filter(Boolean).join("-"))
      .filter(Boolean),
  ),
];
