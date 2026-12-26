import { useState, type FormEvent } from "react";
import { Dialog } from "../components/Dialog";
import { addDays, CLOSE_DAYS, isClose } from "./logic";
import { formatDate, plannedText } from "./format";
import type { TaskFields } from "../api/taskTypes";
import type { Ask } from "./useActions";

interface Props {
  ask: Ask;
  today: string;
  twoDates: boolean;
  onAnswer: (extra: TaskFields | null) => void;
}

export function Asks({ ask, today, twoDates, onAnswer }: Props) {
  return ask.kind === "waiting" ? (
    <Waiting ask={ask} twoDates={twoDates} onAnswer={onAnswer} />
  ) : (
    <Lifted ask={ask} today={today} onAnswer={onAnswer} />
  );
}

function Waiting({ ask, twoDates, onAnswer }: Omit<Props, "today">) {
  const field = twoDates ? "scheduled" : "due";
  const before = ask.task[field] ?? "";
  const [who, setWho] = useState(ask.task.waiting_on);
  const [when, setWhen] = useState(before);
  const save = (event: FormEvent) => {
    event.preventDefault();
    const extra: TaskFields = {};
    if (who.trim() !== ask.task.waiting_on) extra.waiting_on = who.trim() || null;
    if (when !== before) extra[field] = when || null;
    onAnswer(extra);
  };
  return (
    <Dialog title="Waiting" onClose={() => onAnswer(null)}>
      <p className="muted">{ask.task.title}</p>
      <form onSubmit={save}>
        <label className="field">
          On whom
          <input value={who} onChange={(e) => setWho(e.target.value)} />
        </label>
        <label className="field">
          Look again
          <input type="date" value={when} onChange={(e) => setWhen(e.target.value)} />
        </label>
        <p className="note">Both can stay empty.</p>
        <div className="buttons">
          <button type="submit" className="btn is-main">
            Save
          </button>
          <button type="button" className="btn" onClick={() => onAnswer(null)}>
            Cancel
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function Lifted({ ask, today, onAnswer }: Omit<Props, "twoDates">) {
  const { due, scheduled, title } = ask.task;
  // Only the dates that are close keep it up; the other one stays.
  const both = (day: string | null): TaskFields => ({
    ...(isClose(scheduled, today) && { scheduled: day }),
    ...(isClose(due, today) && { due: day }),
  });
  const [later, setLater] = useState(addDays(today, 30));
  const usable = later > addDays(today, CLOSE_DAYS);
  return (
    <Dialog title="The date keeps it up" onClose={() => onAnswer(null)}>
      <p>
        "{title}" is {isClose(due, today) ? `due ${formatDate(due!)}` : plannedText(scheduled!, today)}. A task
        with a date within 7 days shows as Prioritized, so moving it to Backlog would change nothing you see.
      </p>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (usable) onAnswer(both(later));
        }}
      >
        <label className="field">
          A later date
          <input type="date" value={later} onChange={(e) => setLater(e.target.value)} />
        </label>
        <div className="buttons">
          <button type="submit" className="btn is-main" disabled={!usable}>
            Set this date
          </button>
          <button type="button" className="btn" onClick={() => onAnswer(both(null))}>
            No date
          </button>
          <button type="button" className="btn" onClick={() => onAnswer(null)}>
            Cancel
          </button>
        </div>
      </form>
    </Dialog>
  );
}
