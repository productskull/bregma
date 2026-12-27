// The controls for a task's fields, used by More and by the details. Each saves on change.
import { useId, useState } from "react";
import type { Priority, Status, Task, TaskFields } from "../api/taskTypes";
import { usePage } from "./context";
import { PRIORITIES, PRIORITY_NAMES, STATUSES, STATUS_NAMES, typedTags } from "./logic";
import type { Outcome } from "./useTasks";

interface TextProps {
  label: string;
  value: string;
  type?: "text" | "date";
  suggestions?: string[];
  disabled?: boolean;
  onSave: (value: string) => Promise<Outcome> | void;
}

/** Saves on Enter or on leaving. What was typed stays when saving did not work. */
export function TextField({ label, value, type = "text", suggestions, ...rest }: TextProps) {
  const [draft, setDraft] = useState<string | null>(null);
  const [kept, setKept] = useState(false);
  const list = useId();

  const commit = async () => {
    if (draft === null) return;
    const typed = type === "date" ? draft : draft.trim();
    if (typed === value) return setDraft(null);
    const outcome = await rest.onSave(typed);
    const worked = !outcome || (!outcome.failed && outcome.conflict === undefined);
    setKept(!worked);
    // Typing may have gone on in the meantime.
    if (worked) setDraft((now) => (now === draft ? null : now));
  };

  return (
    <label className="control">
      <span>{label}</span>
      <input
        type={type}
        value={draft ?? value}
        list={suggestions ? list : undefined}
        disabled={rest.disabled}
        onChange={(event) => setDraft(event.target.value)}
        onBlur={() => void commit()}
        onKeyDown={(event) => {
          if (event.key === "Enter") {
            event.preventDefault();
            void commit();
          }
        }}
      />
      {kept && draft !== null && <small className="note">Now: {value || "empty"}</small>}
      {suggestions && (
        <datalist id={list}>
          {suggestions.map((option) => (
            <option key={option} value={option} />
          ))}
        </datalist>
      )}
    </label>
  );
}

interface Props {
  task: Task;
  projects: string[];
  people: string[];
  onSet: (set: TaskFields) => Promise<Outcome>;
}

export function Fields({ task, projects, people, onSet }: Props) {
  const disabled = !task.editable;
  const { twoDates, tags } = usePage();
  return (
    <div className="controls">
      <label className="control">
        <span>Status</span>
        <select
          value={task.status}
          disabled={disabled}
          onChange={(e) => void onSet({ status: e.target.value as Status })}
        >
          {STATUSES.map((value) => (
            <option key={value} value={value}>
              {STATUS_NAMES[value]}
            </option>
          ))}
        </select>
      </label>
      <label className="control">
        <span>Priority</span>
        <select
          value={task.priority}
          disabled={disabled}
          onChange={(e) => void onSet({ priority: e.target.value as Priority })}
        >
          {PRIORITIES.filter((p) => p !== "untriaged" || task.priority === p).map((value) => (
            <option key={value} value={value}>
              {PRIORITY_NAMES[value]}
            </option>
          ))}
        </select>
      </label>
      {twoDates && (
        <TextField
          label="Scheduled"
          type="date"
          value={task.scheduled ?? ""}
          disabled={disabled}
          onSave={(scheduled) => onSet({ scheduled: scheduled || null })}
        />
      )}
      <TextField
        label={twoDates ? "Due" : "Date"}
        type="date"
        value={task.due ?? ""}
        disabled={disabled}
        onSave={(due) => onSet({ due: due || null })}
      />
      <TextField
        label="Project"
        value={task.project}
        suggestions={projects}
        disabled={disabled}
        onSave={(project) => onSet({ project: project || null })}
      />
      <TextField
        label="Person"
        value={task.assignee.join(", ")}
        suggestions={people}
        disabled={disabled}
        onSave={(typed) => {
          const assignee = typed.split(",").map((p) => p.trim()).filter(Boolean);
          return onSet({ assignee: assignee.length ? assignee : null });
        }}
      />
      <TextField
        label="Waiting on"
        value={task.waiting_on}
        disabled={disabled}
        onSave={(who) => onSet({ waiting_on: who || null })}
      />
      <TextField
        label="Tags"
        value={task.tags.join(", ")}
        suggestions={tags}
        disabled={disabled}
        onSave={(typed) => {
          const wanted = typedTags(typed);
          return onSet({ tags: wanted.length ? wanted : null });
        }}
      />
    </div>
  );
}
