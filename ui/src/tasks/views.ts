// Saved views, and the screen as an address: the view, what differs from it, the open task.
import type { Filters, View } from "../api/taskTypes";

export const MAX_VIEWS = 30;
/** Stands for "emptied" where the saved view holds something. */
const NONE = "~";

const LISTS = ["status", "priority", "project", "person", "waiting_on", "tag", "due"] as const;
const PLAIN = ["layout", "group", "lanes", "sort"] as const;

export const NO_FILTERS: Filters = {
  text: "",
  focus: null,
  status: [],
  priority: [],
  project: [],
  person: [],
  waiting_on: [],
  tag: [],
  due: [],
};

/** Shown when the server has no view at all, so the page still works. */
export const FALLBACK: View = {
  id: "all",
  name: "All",
  filters: NO_FILTERS,
  layout: "list",
  group: "priority",
  lanes: "none",
  sort: "order",
  show: ["status", "due", "project"],
};

const same = (a: string[], b: string[]) =>
  a.length === b.length && a.every((value) => b.includes(value));

export function sameScreen(a: View, b: View): boolean {
  return (
    a.filters.text === b.filters.text &&
    a.filters.focus === b.filters.focus &&
    LISTS.every((key) => same(a.filters[key], b.filters[key])) &&
    PLAIN.every((key) => a[key] === b[key]) &&
    same(a.show, b.show)
  );
}

/** The filters that hold something, each as a list of words. "" means "has none". */
export function filtersInUse({ filters }: View): Record<string, string[]> {
  const used: Record<string, string[]> = {};
  if (filters.text) used.text = [filters.text];
  if (filters.focus) used.focus = [filters.focus];
  for (const key of LISTS) if (filters[key].length > 0) used[key] = [...filters[key]];
  return used;
}

/** The parameters for a screen, holding only what differs from the saved view. */
export function toParams(screen: View, saved: View, task: string | null): URLSearchParams {
  const params = new URLSearchParams({ view: saved.id });
  const { filters } = screen;
  if (filters.text !== saved.filters.text) params.set("q", filters.text);
  if (filters.focus !== saved.filters.focus) params.set("focus", filters.focus ?? NONE);
  for (const key of LISTS) {
    const values: string[] = filters[key];
    if (same(values, saved.filters[key])) continue;
    if (values.length === 0) params.append(key, NONE);
    else values.forEach((value) => params.append(key, value));
  }
  for (const key of PLAIN) if (screen[key] !== saved[key]) params.set(key, screen[key]);
  if (!same(screen.show, saved.show)) params.set("show", screen.show.join(",") || NONE);
  if (task) params.set("task", task);
  return params;
}

export function fromParams(params: URLSearchParams, views: View[]) {
  const saved = views.find((view) => view.id === params.get("view")) ?? views[0] ?? FALLBACK;
  const screen: View = { ...saved, filters: { ...saved.filters } };
  const filters = screen.filters as unknown as Record<string, unknown>;
  const text = params.get("q");
  if (text !== null) filters.text = text;
  const focus = params.get("focus");
  if (focus !== null) filters.focus = focus === NONE ? null : focus;
  for (const key of LISTS) {
    if (params.has(key)) filters[key] = params.getAll(key).filter((value) => value !== NONE);
  }
  const plain = screen as unknown as Record<string, unknown>;
  for (const key of PLAIN) if (params.has(key)) plain[key] = params.get(key);
  const show = params.get("show");
  if (show !== null) plain.show = show === NONE ? [] : show.split(",");
  return { saved, screen, task: params.get("task") };
}

export function viewId(name: string, views: View[]): string {
  const base =
    name
      .toLowerCase()
      .normalize("NFKD")
      .replace(/\p{Mark}/gu, "")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "")
      .slice(0, 36) || "view";
  let id = base;
  for (let n = 2; views.some((view) => view.id === id); n++) id = `${base}-${n}`;
  return id;
}

export function moveView(views: View[], id: string, step: -1 | 1): View[] {
  const from = views.findIndex((view) => view.id === id);
  const to = from + step;
  if (from < 0 || to < 0 || to >= views.length) return views;
  const next = [...views];
  [next[from], next[to]] = [next[to]!, next[from]!];
  return next;
}

/** Brings back the first views that are missing; touches no others. */
export function restoreViews(views: View[], defaults: View[]): View[] {
  const missing = defaults.filter((first) => !views.some((view) => view.id === first.id));
  return [...views, ...missing].slice(0, MAX_VIEWS);
}
