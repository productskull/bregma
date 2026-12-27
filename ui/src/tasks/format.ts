import type { Brief } from "../api/briefs";
import type { Task } from "../api/taskTypes";
import { PRIORITY_NAMES, STATUS_NAMES, addDays } from "./logic";

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

/** "Mon 28.12.2026" */
export function formatDate(day: string): string {
  const [year, month, date] = day.split("-");
  const weekday = WEEKDAYS[new Date(`${day}T00:00:00Z`).getUTCDay()];
  return `${weekday} ${date}.${month}.${year}`;
}

export function dueText(day: string, today: string): string {
  if (day === today) return "due today";
  if (day === addDays(today, 1)) return "due tomorrow";
  return `${day < today ? "overdue" : "due"} ${formatDate(day)}`;
}

/** "planned for Mon 28.12.2026", also when that day has passed: it is no deadline. */
export function plannedText(day: string, today: string): string {
  if (day === today) return "planned for today";
  if (day === addDays(today, 1)) return "planned for tomorrow";
  return `planned for ${formatDate(day)}`;
}

/** The dates of a row. A plan for today or after the last day says nothing new. */
export function dateTexts(task: Task, today: string): { key: string; text: string; late: boolean }[] {
  const { due, scheduled } = task;
  const parts = [];
  if (scheduled && scheduled !== today && (!due || scheduled < due)) {
    parts.push({ key: "scheduled", text: plannedText(scheduled, today), late: false });
  }
  if (due) parts.push({ key: "due", text: dueText(due, today), late: due < today });
  return parts;
}

/** A task as text for an agent session. */
export function agentText(task: Task, path: string, brief?: Brief | null): string {
  const lines = [
    `File: ${path}`,
    `Title: ${task.title}`,
    `Status: ${task.status_raw ?? STATUS_NAMES[task.status]}`,
    `Priority: ${task.priority_raw ?? PRIORITY_NAMES[task.priority]}`,
  ];
  if (task.due || task.due_raw) lines.push(`Due: ${task.due ? formatDate(task.due) : task.due_raw}`);
  if (task.scheduled) lines.push(`Planned for: ${formatDate(task.scheduled)}`);
  if (task.project) lines.push(`Project: ${task.project}`);
  if (task.assignee.length) lines.push(`Person: ${task.assignee.join(", ")}`);
  if (task.waiting_on) lines.push(`Waiting on: ${task.waiting_on}`);
  if (task.tags.length) lines.push(`Tags: ${task.tags.join(", ")}`);
  if (brief?.verdict === "brief") {
    lines.push("", `Where it stands: ${brief.stands}`, `Start here: ${brief.start}`);
    if (brief.decide) lines.push(`To decide: ${brief.decide}`);
  }
  return lines.join("\n");
}
