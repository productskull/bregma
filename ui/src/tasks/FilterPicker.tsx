// "Add a filter": choose a field, then its values. Also the words for the filters in use.
import { useState } from "react";
import type { Filters, Task } from "../api/taskTypes";
import {
  DUE_NAMES,
  DUES,
  isFinished,
  PRIORITIES,
  PRIORITY_NAMES,
  STATUS_NAMES,
  STATUSES,
  valuesOf,
} from "./logic";

export type FieldKey = Exclude<keyof Filters, "text">;

export const FILTER_NAMES: Record<FieldKey, string> = {
  focus: "Focus",
  status: "Status",
  priority: "Priority",
  project: "Project",
  person: "Person",
  waiting_on: "Waiting on",
  tag: "Tag",
  due: "Due",
};

const FOCUS_NAMES = { today: "Today", week: "This week", triage: "Triage" };
const NONE_NAMES = { project: "No project", person: "No one", waiting_on: "No one named", tag: "No tag" };

export function valueName(field: FieldKey, value: string): string {
  if (field === "focus") return FOCUS_NAMES[value as keyof typeof FOCUS_NAMES] ?? value;
  if (field === "status") return STATUS_NAMES[value as keyof typeof STATUS_NAMES] ?? value;
  if (field === "priority") return PRIORITY_NAMES[value as keyof typeof PRIORITY_NAMES] ?? value;
  if (field === "due") return DUE_NAMES[value as keyof typeof DUE_NAMES] ?? value;
  return value || NONE_NAMES[field];
}

function choices(field: FieldKey, tasks: Task[], chosen: string[]): string[] {
  if (field === "focus") return Object.keys(FOCUS_NAMES);
  if (field === "status") return STATUSES;
  if (field === "priority") return PRIORITIES;
  if (field === "due") return DUES;
  if (field === "tag") {
    // A tag nobody needs any more leaves the list with its last open task.
    const used = valuesOf(tasks.filter((task) => !isFinished(task)), field);
    return [...new Set([...used, ...chosen.filter(Boolean)]), ""];
  }
  return [...valuesOf(tasks, field), ""];
}

interface Props {
  filters: Filters;
  tasks: Task[];
  start?: FieldKey;
  onChange: (patch: Partial<Filters>) => void;
}

export function FilterPicker({ filters, tasks, start, onChange }: Props) {
  const [field, setField] = useState<FieldKey | null>(start ?? null);
  if (!field) {
    return (
      <div className="menu">
        {(Object.keys(FILTER_NAMES) as FieldKey[]).map((key) => (
          <button key={key} type="button" className="btn" onClick={(event) => {
            event.currentTarget.closest<HTMLElement>(".pop")?.focus();
            setField(key);
          }}>
            {FILTER_NAMES[key]}
          </button>
        ))}
      </div>
    );
  }
  const single = field === "focus";
  const chosen: string[] = field === "focus" ? (filters.focus ? [filters.focus] : []) : filters[field];
  const set = (value: string, on: boolean) => {
    if (single) return onChange({ focus: on ? (value as Filters["focus"]) : null });
    const next = on ? [...chosen, value] : chosen.filter((other) => other !== value);
    onChange({ [field]: next });
  };
  return (
    <fieldset className="choices">
      <legend>{FILTER_NAMES[field]}</legend>
      {choices(field, tasks, chosen).map((value) => (
        <label key={value} className="choice">
          <input type="checkbox" checked={chosen.includes(value)}
            onChange={(e) => set(value, e.target.checked)} />
          {valueName(field, value)}
        </label>
      ))}
    </fieldset>
  );
}
