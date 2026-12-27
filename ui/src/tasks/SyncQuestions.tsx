import { useState } from "react";
import type { SyncQuestion, Take } from "../api/sync";
import type { Priority, Status } from "../api/taskTypes";
import { Dialog } from "../components/Dialog";
import { formatDate } from "./format";
import { PRIORITY_NAMES, STATUS_NAMES } from "./logic";

const FIELD_NAMES: Record<string, string> = {
  title: "Title",
  status: "Status",
  priority: "Priority",
  scheduled: "Scheduled",
  due: "Due",
  project: "Project",
  assignee: "Person",
  waiting_on: "Waiting on",
  tags: "Tags",
  note: "Note",
  file: "The whole file",
};
const LONG = ["note", "file"];

function valueText(field: string, value: string): string {
  if (field === "status") return STATUS_NAMES[(value || "open") as Status] ?? value;
  if (field === "priority") return PRIORITY_NAMES[(value || "backlog") as Priority] ?? value;
  if (field === "due" && /^\d{4}-\d{2}-\d{2}$/.test(value)) return formatDate(value);
  return value.trim() ? value : "Empty";
}

interface Props {
  questions: SyncQuestion[];
  onClose: () => void;
  onAnswer: (answers: { id: string; take: Take }[]) => void;
}

export function SyncQuestions({ questions, onClose, onAnswer }: Props) {
  const [taken, setTaken] = useState<Record<string, Take>>({});
  const all = questions.every((question) => taken[question.id]);
  return (
    <Dialog title="Changed on both sides" onClose={onClose}>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (all) onAnswer(questions.map(({ id }) => ({ id, take: taken[id]! })));
        }}
      >
        {questions.map((question) => (
          <Choice key={question.id} question={question} taken={taken[question.id]}
            onTake={(take) => setTaken({ ...taken, [question.id]: take })} />
        ))}
        <div className="buttons">
          <button type="submit" className="btn is-main" disabled={!all}>
            Use these
          </button>
          <button type="button" className="btn" onClick={onClose}>
            Not now
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function Choice(props: {
  question: SyncQuestion;
  taken: Take | undefined;
  onTake: (take: Take) => void;
}) {
  const { question, taken, onTake } = props;
  const { id, title, field, both } = question;
  const long = LONG.includes(field);
  const option = (take: Take, label: string, value?: string) => (
    <label className="sync-option">
      <input type="radio" name={id} checked={taken === take} onChange={() => onTake(take)} />
      <span>
        <span className="sync-side">{label}</span>
        {value !== undefined && (
          <span className={long ? "sync-value is-long" : "sync-value"}>
            {valueText(field, value)}
          </span>
        )}
      </span>
    </label>
  );
  return (
    <fieldset className="sync-choice">
      <legend>
        {title}: {FIELD_NAMES[field] ?? field}
      </legend>
      {option("here", "This computer", question.here)}
      {option("there", "The other copy", question.there)}
      {both && option("both", "Keep both")}
    </fieldset>
  );
}
