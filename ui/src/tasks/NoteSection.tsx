import { lazy, Suspense, useState } from "react";
import type { Task, TaskDetail } from "../api/taskTypes";
import { useOnScreen } from "../app/onScreen";
import type { TaskStore } from "./useTasks";

// Markdown is the largest library here; it loads when a note is first shown.
const Note = lazy(() => import("./Note").then((module) => ({ default: module.Note })));

interface Props {
  task: Task;
  detail: TaskDetail;
  store: TaskStore;
  reload: () => void;
}

export function NoteSection({ task, detail, store, reload }: Props) {
  const [edit, setEdit] = useState<{ text: string; version: string; conflict?: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  useOnScreen("editing", edit !== null && edit.text !== detail.note);

  const save = async () => {
    if (!edit) return;
    setBusy(true);
    // The version the writing started on, so a change from outside is noticed.
    const outcome = await store.change(
      { ...task, version: edit.version },
      { note: edit.text },
      "Note saved",
    );
    setBusy(false);
    reload();
    if (outcome.conflict) {
      setEdit({ text: edit.text, version: outcome.conflict.version, conflict: true });
    }
    else if (!outcome.failed && outcome.conflict === undefined) setEdit(null);
  };

  return (
    <section className="note-section" aria-label="Note">
      <h3>Note</h3>
      {(!edit || edit.conflict) &&
        (detail.note.trim() ? (
          <Suspense fallback={<p className="muted">Loading</p>}>
            <Note
              text={detail.note}
              tick={
                task.editable && !edit
                  ? (line, text, checked) =>
                      void store.check(detail, line, text, checked).then(reload)
                  : null
              }
            />
          </Suspense>
        ) : (
          <p className="muted">No note.</p>
        ))}
      {edit ? (
        <form onSubmit={(event) => {
          event.preventDefault();
          void save();
        }}>
          <textarea aria-label="Note text" rows={12} autoFocus value={edit.text}
            onChange={(e) => setEdit({ ...edit, text: e.target.value })} />
          <div className="buttons">
            <button type="submit" className="btn is-main" disabled={busy}>Save note</button>
            <button type="button" className="btn" onClick={() => setEdit(null)}>Cancel</button>
          </div>
        </form>
      ) : (
        task.editable && (
          <button type="button" className="btn"
            onClick={() => setEdit({ text: detail.note, version: detail.version })}>
            Edit note
          </button>
        )
      )}
    </section>
  );
}
