export type Status = "open" | "in-progress" | "waiting" | "done" | "dropped";
export type Priority = "untriaged" | "critical" | "prioritized" | "backlog";

export interface Task {
  name: string;
  version: string;
  editable: boolean;
  title: string;
  status: Status;
  status_raw: string | null;
  priority: Priority;
  priority_raw: string | null;
  shown_priority: Priority;
  lifted_by: "due" | "scheduled" | null;
  /** The day to work on it, or to look at it again. */
  scheduled: string | null;
  scheduled_raw: string | null;
  /** The day it has to be done. */
  due: string | null;
  due_raw: string | null;
  project: string;
  assignee: string[];
  waiting_on: string;
  tags: string[];
  completed: string | null;
  checks: { done: number; total: number };
  place: number | null;
}

export interface TaskDetail extends Task {
  note: string;
  other: { key: string; value: string }[];
}

export interface TaskList {
  today: string;
  folder: { path: string; exists: boolean };
  /** False where the files hold only one date for each task. It is `due` then. */
  two_dates: boolean;
  tasks: Task[];
  finished: Task[];
  bad_dates: number;
  unreadable: number;
}

/** The fields a change may set. `null` empties one. */
export interface TaskFields {
  title?: string;
  status?: Status;
  priority?: Priority;
  scheduled?: string | null;
  due?: string | null;
  project?: string | null;
  assignee?: string[] | null;
  waiting_on?: string | null;
  tags?: string[] | null;
}

export interface Changed {
  task: Task | TaskDetail;
  undo: string;
}

export type Focus = "today" | "week" | "triage";
export type DueFilter = "overdue" | "today" | "7days" | "later" | "none";
export type Layout = "list" | "board";
export type Group = "none" | "priority" | "status" | "project" | "person" | "due" | "tag";
export type Lanes = "none" | "priority" | "project" | "person" | "tag";
export type Sort = "order" | "due" | "title" | "newest";
export type ShowField =
  "status" | "priority" | "due" | "project" | "person" | "waiting_on" | "tag" | "checks";

export interface Filters {
  text: string;
  focus: Focus | null;
  status: Status[];
  priority: Priority[];
  project: string[];
  person: string[];
  waiting_on: string[];
  tag: string[];
  due: DueFilter[];
}

export interface View {
  id: string;
  name: string;
  filters: Filters;
  layout: Layout;
  group: Group;
  lanes: Lanes;
  sort: Sort;
  show: ShowField[];
}

export interface Views {
  version: string;
  views: View[];
  defaults?: View[];
}
