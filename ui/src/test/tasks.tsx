// Invented garden tasks, the five first views and a small server that remembers changes.
import { render, screen } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router";
import type { Task, View } from "../api/taskTypes";
import { App } from "../app/App";
import { applySet, withShown } from "../tasks/changes";
import { NO_FILTERS } from "../tasks/views";
import { failure, json, mockServer } from "./fixtures";

export const TODAY = "2026-12-25"; // a Friday

export function task(name: string, patch: Partial<Task> = {}): Task {
  const base: Task = {
    name: `${name}.md`,
    version: `${name}-1`,
    editable: true,
    title: name.charAt(0).toUpperCase() + name.slice(1).replace(/-/g, " "),
    status: "open",
    status_raw: null,
    priority: "prioritized",
    priority_raw: null,
    shown_priority: "prioritized",
    lifted_by: null,
    scheduled: null,
    scheduled_raw: null,
    due: null,
    due_raw: null,
    project: "",
    assignee: [],
    waiting_on: "",
    tags: [],
    completed: null,
    checks: { done: 0, total: 0 },
    place: null,
    ...patch,
  };
  return withShown(base, TODAY);
}

export function view(id: string, patch: Partial<View> = {}, filters = {}): View {
  return {
    id,
    name: id.charAt(0).toUpperCase() + id.slice(1),
    layout: "list",
    group: "priority",
    lanes: "none",
    sort: "order",
    show: ["status", "due", "project", "waiting_on", "tag"],
    ...patch,
    filters: { ...NO_FILTERS, ...filters },
  };
}

export const firstViews = [
  view("all"),
  view("triage", { group: "none", sort: "due" }, { focus: "triage" }),
  view("house", {}, { project: ["house"] }),
  view("week", { name: "This week", layout: "board", lanes: "priority" }, { focus: "week" }),
];

export const garden = () => [
  task("prune-apples", { priority: "critical", project: "orchard" }),
  task("order-seeds", { project: "house", assignee: ["robin"] }),
  task("fix-gate", { project: "house" }),
  task("oil-tools", { priority: "backlog", due: "2026-12-28" }),
  task("new-seeds-mail", { priority: "untriaged" }),
];

export interface Call {
  method: string;
  path: string;
  body: Record<string, unknown>;
}

export function gardenServer(
  tasks: Task[] = garden(),
  options: {
    views?: View[];
    note?: string;
    twoDates?: boolean;
    handlers?: Parameters<typeof mockServer>[0];
  } = {},
) {
  const state = { tasks: [...tasks], views: options.views ?? firstViews };
  const calls: Call[] = [];
  const list = () => ({
    today: TODAY,
    folder: { path: "beds", exists: true },
    two_dates: options.twoDates ?? false,
    tasks: state.tasks.filter((t) => t.status !== "done" && t.status !== "dropped"),
    finished: state.tasks.filter((t) => t.status === "done"),
    bad_dates: 0,
    unreadable: 0,
  });
  const record = (path: string, init: RequestInit) => {
    const call = {
      method: init.method ?? "GET",
      path,
      body: init.body ? JSON.parse(String(init.body)) : {},
    };
    if (call.method !== "GET") calls.push(call);
    return call;
  };
  let added = 0;
  const handlers: NonNullable<Parameters<typeof mockServer>[0]> = {
    "/tasks": (init) => {
      const { method, body } = record("/tasks", init);
      if (method === "GET") return json(list());
      const made = applySet(task(`new-${++added}`, { priority: "backlog" }), body, TODAY);
      state.tasks.push(made);
      return json({ task: made, undo: "u-add" }, 201);
    },
    "/views": (init) => {
      const { method, body } = record("/views", init);
      if (method === "PUT") state.views = body.views as View[];
      return json({ version: "v1", views: state.views, defaults: firstViews });
    },
    "/tasks/order": (init) => {
      record("/tasks/order", init);
      return json({ order: [] });
    },
    "/undo/u-1": (init) => {
      record("/undo/u-1", init);
      return json({ task: tasks[0] });
    },
    "/undo/u-add": (init) => {
      record("/undo/u-add", init);
      state.tasks = state.tasks.filter((t) => !t.name.startsWith("new-"));
      return json({ task: null });
    },
  };
  for (const { name } of tasks) {
    handlers[`/tasks/${name}`] = (init) => {
      const { method, body } = record(`/tasks/${name}`, init);
      const at = state.tasks.findIndex((t) => t.name === name);
      const now = state.tasks[at];
      if (!now) return failure(404, "not_found", "There is no such task.");
      if (method === "GET") return json({ ...now, note: options.note ?? "", other: [] });
      const next = { ...applySet(now, (body.set ?? {}) as object, TODAY), version: `${now.version}+` };
      state.tasks[at] = next;
      return json({ task: next, undo: "u-1" });
    };
  }
  mockServer({ ...handlers, ...options.handlers });
  return { state, calls };
}

let address = "";
function Address() {
  const location = useLocation();
  address = location.pathname + location.search;
  return null;
}
export const currentAddress = () => address;

export async function openTasks(path = "/tasks") {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
      <Address />
    </MemoryRouter>,
  );
  await screen.findByRole("navigation", { name: "Views" });
}
