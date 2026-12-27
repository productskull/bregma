import { useState } from "react";
import { IconButton } from "../components/IconButton";
import { SyncQuestions } from "./SyncQuestions";
import type { Sync } from "./useSync";

export function agoText(last: string, now: number): string {
  const minutes = Math.floor((now - Date.parse(last)) / 60_000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return minutes === 1 ? "1 minute ago" : `${minutes} minutes ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return hours === 1 ? "1 hour ago" : `${hours} hours ago`;
  const days = Math.floor(hours / 24);
  return days === 1 ? "yesterday" : `${days} days ago`;
}

/** The quiet line. Nothing at all while syncing is off. */
export function SyncLine({ sync }: { sync: Sync }) {
  const { state } = sync;
  if (!state) return null;
  const { running, last, problem, questions } = state;
  const wrong = problem !== null || questions.length > 0;
  const words = running
    ? "Syncing"
    : wrong || !last
      ? "Not synced"
      : agoText(last, Date.now());
  return (
    <p className="sync">
      <span role="status">
        {!running && !wrong && last && <span className="sr">Synced </span>}
        {words}
      </span>
      <IconButton icon="sync" label="Sync now" bare className={running ? "is-running" : ""}
        disabled={running} onClick={sync.now} />
    </p>
  );
}

/** What stands out: something is wrong, or a choice is needed. */
export function SyncTrouble({ sync }: { sync: Sync }) {
  const [choosing, setChoosing] = useState(false);
  const { state, failed } = sync;
  if (!state) return null;
  const { problem, questions, running } = state;
  const count = questions.length;
  return (
    <>
      {problem && (
        <div className="alert" role="alert">
          <p>{problem.message}</p>
          {problem.files.length > 0 && (
            <ul className="sync-files">
              {problem.files.map((file) => (
                <li key={file}>{file}</li>
              ))}
            </ul>
          )}
        </div>
      )}
      {failed && <p className="alert" role="alert">{failed}</p>}
      {count > 0 && (
        <div className="alert" role="alert">
          <p>
            {count === 1 ? "One thing was" : `${count} things were`} changed on both sides. Nothing
            is synced until you choose.
          </p>
          <button type="button" className="btn" disabled={running} onClick={() => setChoosing(true)}>
            Choose
          </button>
        </div>
      )}
      {choosing && count > 0 && (
        <SyncQuestions key={questions.map((q) => q.id).join()} questions={questions}
          onClose={() => setChoosing(false)}
          onAnswer={(answers) => {
            setChoosing(false);
            void sync.answer(answers);
          }} />
      )}
    </>
  );
}
