import type { Task } from "../api/taskTypes";
import { usePage } from "./context";
import { dateTexts, formatDate } from "./format";
import { PRIORITY_NAMES, STATUS_NAMES } from "./logic";

/** The small line of a task: the fields chosen for the view. */
export function Meta({ task }: { task: Task }) {
  const { screen, today, briefs } = usePage();
  const show = new Set(screen.show);
  const parts: { key: string; text: string; tone?: string }[] = [];
  const add = (key: string, text: string, tone?: string) => parts.push({ key, text, tone });
  if (show.has("status") && (task.status !== "open" || task.status_raw)) {
    add("status", task.status_raw ?? STATUS_NAMES[task.status]);
  }
  if (show.has("priority")) add("priority", PRIORITY_NAMES[task.shown_priority]);
  if (show.has("due") && task.status === "done") {
    if (task.due) add("due", formatDate(task.due));
  } else if (show.has("due")) {
    for (const { key, text, late } of dateTexts(task, today)) add(key, text, late ? "is-critical" : undefined);
  }
  if (show.has("project") && task.project) add("project", task.project);
  if (show.has("person") && task.assignee.length) add("person", task.assignee.join(", "));
  if (show.has("waiting_on") && task.waiting_on) {
    add("waiting", `waiting on ${task.waiting_on}`, "is-cut");
  }
  if (show.has("tag") && task.tags.length) {
    add("tags", task.tags.map((tag) => `#${tag}`).join(" "), "is-cut");
  }
  if (show.has("checks") && task.checks.total) {
    add("checks", `${task.checks.done}/${task.checks.total} ticked`);
  }
  const { verdict, last_day } = briefs.state?.briefs[task.name] ?? {};
  if (last_day && !task.due && task.status !== "done") {
    add("last-day", `names a last day, ${formatDate(last_day)}`, "is-brief");
  }
  if (task.status !== "done" && verdict === "brief") add("brief", "has a brief", "is-brief");
  if (task.status !== "done" && verdict === "ask") add("brief", "has a question", "is-brief");
  if (parts.length === 0) return null;
  return (
    <span className="meta">
      {parts.map(({ key, text, tone }) => (
        <span key={key} className={tone} title={tone === "is-cut" ? text : undefined}>
          {text}
        </span>
      ))}
    </span>
  );
}
