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
  lifted_by: "due" | null;
  due: string | null;
  due_raw: string | null;
  project: string;
  assignee: string[];
  waiting_on: string;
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
  due?: string | null;
  project?: string | null;
  assignee?: string[] | null;
  waiting_on?: string | null;
}

export interface Changed {
  task: Task | TaskDetail;
  undo: string;
}

export type Focus = "today" | "week" | "triage";
export type DueFilter = "overdue" | "today" | "7days" | "later" | "none";
export type Layout = "list" | "board";
export type Group = "none" | "priority" | "status" | "project" | "person" | "due";
export type Lanes = "none" | "priority" | "project" | "person";
export type Sort = "order" | "due" | "title" | "newest";
export type ShowField = "status" | "priority" | "due" | "project" | "person" | "waiting_on" | "checks";

export interface Filters {
  text: string;
  focus: Focus | null;
  status: Status[];
  priority: Priority[];
  project: string[];
  person: string[];
  waiting_on: string[];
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
