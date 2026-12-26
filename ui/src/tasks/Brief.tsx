// The brief of the open task: three short parts, and the rest folded. All of it is outside text.
import { useState, type FormEvent } from "react";
import type { Brief as BriefData } from "../api/briefs";
import type { Task, TaskDetail } from "../api/taskTypes";
import { whenText } from "../status/words";
import { usePage } from "./context";
import { formatDate } from "./format";

interface Props {
  task: Task;
  detail: TaskDetail | null;
  found: { brief: BriefData | null; fresh: boolean } | null;
  reload: () => void;
}

export function BriefSection({ task, detail, found, reload }: Props) {
  const { briefs, act } = usePage();
  const { state, running, refused, start } = briefs;
  if (!state || task.status === "done" || task.status === "dropped") return null;
  const brief = found?.brief ?? null;
  const mine = state.running?.names.includes(task.name) ?? false;
  const failed = !mine && state.failed[task.name];
  const make = (label: string) => (
    <button type="button" className="link" disabled={running} onClick={() => void start(task.name)}>
      {label}
    </button>
  );
  return (
    <section className="brief" aria-label="Brief">
      {mine && <p className="note" role="status">Preparing a brief</p>}
      {failed && <p className="note">Could not be prepared. {failed}</p>}
      {refused && <p className="alert" role="alert">{refused}</p>}
      {!brief && !mine && found && <p className="brief-foot">{make("Brief this")}</p>}
      {brief?.verdict === "clear" && !mine && (
        <p className="brief-foot">
          <span>Clear enough without a brief</span>
          {make("Brief it anyway")}
        </p>
      )}
      {brief?.verdict === "ask" && !mine && detail && (
        <Question key={`${task.name}-${brief.at}`} task={task} detail={detail} question={brief.question}
          reload={reload} />
      )}
      {brief?.verdict === "brief" && (
        <>
          <Parts brief={brief} />
          <p className="brief-foot">
            <span>
              {found?.fresh ? `Made ${whenText(brief.at, new Date())}` : "Made before the last change"}
            </span>
            {!mine && make("Make again")}
          </p>
        </>
      )}
      {brief?.deadline && !task.due && task.editable && (
        <div className="brief-due">
          <p>
            The text names a last day: "{brief.deadline.quote}"
          </p>
          <button type="button" className="btn"
            onClick={() => void act(task, { due: brief.deadline!.date })}>
            Set due {formatDate(brief.deadline.date)}
          </button>
        </div>
      )}
    </section>
  );
}

function Parts({ brief }: { brief: BriefData }) {
  const unread = [...brief.cut, ...brief.left_out];
  const more = brief.use.length + brief.careful.length + brief.sources.length + unread.length > 0;
  return (
    <>
      <h3>Where it stands</h3>
      <p>{brief.stands}</p>
      <h3>Start here</h3>
      <p className="brief-start">{brief.start}</p>
      {brief.decide && (
        <>
          <h3>You decide</h3>
          <p>{brief.decide}</p>
        </>
      )}
      {more && (
        <details>
          <summary>More</summary>
          {brief.use.map((use, i) => (
            <Use key={i} {...use} />
          ))}
          {brief.careful.length > 0 && (
            <>
              <h4>Good to know</h4>
              <ul>
                {brief.careful.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            </>
          )}
          {brief.sources.length > 0 && <p className="note">From {brief.sources.join(", ")}</p>}
          {unread.length > 0 && (
            <p className="note">Not read, or only in part: {unread.join(", ")}</p>
          )}
        </details>
      )}
    </>
  );
}

function Use({ what, text }: { what: string; text: string }) {
  const [copied, setCopied] = useState("");
  const copy = () =>
    navigator.clipboard.writeText(text).then(
      () => setCopied("Copied"),
      () => setCopied("Could not copy"),
    );
  return (
    <div className="brief-use">
      {what && <h4>{what}</h4>}
      <p className="brief-text">{text}</p>
      <button type="button" className="link" aria-label={`Copy ${what || "this"}`} onClick={() => void copy()}>
        Copy
      </button>
      <span className="note" role="status">{copied}</span>
    </div>
  );
}

/** Too little is known: the answer goes into the note, then the task is looked at again. */
function Question({ task, detail, question, reload }: {
  task: Task;
  detail: TaskDetail;
  question: string;
  reload: () => void;
}) {
  const { store, briefs, today } = usePage();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (!text.trim()) return;
    setBusy(true);
    const day = formatDate(today).slice(4);
    const line = `${day}: ${question}\n${text.trim()}`;
    const note = detail.note.trim() ? `${detail.note.replace(/\n+$/, "")}\n\n${line}\n` : `${line}\n`;
    const outcome = await store.change({ ...task, version: detail.version }, { note }, "Added to the note");
    setBusy(false);
    reload();
    if (!outcome.failed && outcome.conflict === undefined) void briefs.start(outcome.task?.name ?? task.name);
  };
  return (
    <form onSubmit={(event) => void save(event)}>
      <label className="brief-question">
        <span>{question}</span>
        <textarea rows={3} value={text} onChange={(event) => setText(event.target.value)} />
      </label>
      <div className="buttons">
        <button type="submit" className="btn" disabled={busy || briefs.running || !text.trim() || !task.editable}>
          Add to the note
        </button>
      </div>
    </form>
  );
}
