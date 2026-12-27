// The open task: its fields, its note and where it is.
import { useEffect, useRef, useState } from "react";
import type { Task } from "../api/taskTypes";
import { IconButton } from "../components/IconButton";
import { BriefSection } from "./Brief";
import { usePage } from "./context";
import { Fields, TextField } from "./Fields";
import { agentText, dueText, plannedText } from "./format";
import { NoteSection } from "./NoteSection";
import { useBrief } from "./useBriefs";
import { useDetail } from "./useDetail";

interface Props {
  name: string;
  /** The task as the list has it, which may be ahead of the file read for the note. */
  listed: Task | undefined;
  /** The tasks folder on disk, for the paths. */
  folder: string;
  onClose: () => void;
}

export function Details({ name, listed, folder, onClose }: Props) {
  const { today, store, act, projects, people, briefs } = usePage();
  const { detail, error, reload } = useDetail(name, listed?.version);
  const task = listed ?? detail;
  const found = useBrief(name, task?.version, briefs.state?.briefs[name]?.at);
  const heading = useRef<HTMLHeadingElement>(null);
  const [copied, setCopied] = useState<string | null>(null);

  useEffect(() => {
    heading.current?.focus();
    setCopied(null);
  }, [name]);

  const finished = task?.status === "done" || task?.status === "dropped";
  const path = `${folder}/${finished ? "archive/" : ""}${name}`;
  const copy = (text: string, said: string) =>
    navigator.clipboard.writeText(text).then(
      () => setCopied(said),
      () => setCopied("Could not copy."),
    );

  return (
    <aside className="details" aria-label="Task details">
      <div className="details-head">
        <h2 tabIndex={-1} ref={heading}>{task?.title ?? "Task"}</h2>
        <IconButton icon="close" label="Close" bare onClick={onClose} />
      </div>
      {!task && !error && <p className="muted">Loading</p>}
      {error && (
        <div className="alert" role="alert">
          <p>{error}</p>
          <button type="button" className="btn" onClick={reload}>Try again</button>
        </div>
      )}
      {task && (
        <>
          {!task.editable && (
            <p className="alert">
              This file's block has no end, so it can be read but not changed.
            </p>
          )}
          <BriefSection task={task} detail={detail} found={found} reload={reload} />
          <div className="controls is-wide" key={`title-${name}`}>
            <TextField label="Title" value={task.title} disabled={!task.editable}
              onSave={(title) => (title ? act(task, { title }) : undefined)} />
          </div>
          <Fields key={`fields-${name}`} task={task} projects={projects} people={people}
            onSet={(set) => act(task, set)} />
          {task.lifted_by && (
            <p className="note">
              Shown as Prioritized because of the date:{" "}
              {task.lifted_by === "due"
                ? dueText(task.due!, today)
                : plannedText(task.scheduled!, today)}.
            </p>
          )}
          {task.scheduled && task.due && task.scheduled > task.due && !finished && (
            <p className="note">Scheduled for a day after it is due.</p>
          )}
          {[
            ["status", task.status_raw],
            ["priority", task.priority_raw],
            ["scheduled", task.scheduled_raw],
            ["due", task.due_raw],
          ].map(
            ([field, raw]) =>
              raw && (
                <p key={field} className="note">
                  The file says {field} "{raw}". It stays until you change it.
                </p>
              ),
          )}
          {task.completed && <p className="note">Finished {task.completed}</p>}
          {detail && detail.other.length > 0 && (
            <dl className="kv">
              {detail.other.map(({ key, value }) => (
                <div key={key} className="kv-pair">
                  <dt>{key}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
          )}
          {detail && (
            <NoteSection key={`note-${name}`} task={task} detail={detail} store={store} reload={reload} />
          )}
          <div className="details-foot">
            <code>{name}</code>
            <div className="buttons">
              <button type="button" className="btn" onClick={() => void copy(path, "Path copied.")}>
                Copy path
              </button>
              <button type="button" className="btn"
                onClick={() => void copy(agentText(task, path, found?.brief), "Copied for an agent.")}>
                Copy for an agent
              </button>
            </div>
            <p className="note" role="status">{copied}</p>
          </div>
        </>
      )}
    </aside>
  );
}
