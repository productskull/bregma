import { useState } from "react";
import { checkForUpdates, type UpdateAnswer } from "../api/update";
import { useApp } from "../app/context";

const HOW = {
  checkout: "This Bregma runs from its source. Update it there with git.",
  other: "Update it the way it was installed.",
};

/** The version, and a button that asks for a newer one. Nothing is asked before the click. */
export function UpdateCheck() {
  const { boot } = useApp();
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<UpdateAnswer | null>(null);
  const [error, setError] = useState<string | null>(null);

  const check = () => {
    if (busy) return;
    setBusy(true);
    setAnswer(null);
    setError(null);
    checkForUpdates(boot.token)
      .then(setAnswer, (failure: Error) => setError(failure.message))
      .finally(() => setBusy(false));
  };

  return (
    <div className="update">
      <p>
        <span>{boot.app.version}</span>
        <button type="button" className="btn" aria-disabled={busy} onClick={check}>
          Check for updates
        </button>
      </p>
      <div role="status">
        {busy && <p className="note">Asking PyPI</p>}
        {error && <p>{error}</p>}
        {answer && !answer.newer && <p>This is the newest version.</p>}
        {answer?.newer && (
          <>
            <p>
              {answer.newest} is out.{" "}
              <a href={answer.notes} target="_blank" rel="noreferrer">
                What is new
              </a>
            </p>
            <p>
              {answer.installed === "tool" ? (
                <>
                  Run in a terminal: <code>bregma update</code>
                </>
              ) : (
                HOW[answer.installed]
              )}
            </p>
          </>
        )}
      </div>
    </div>
  );
}
