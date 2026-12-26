// What waits, the run that goes, and the two ways to start something.
import { runWiki, type WikiState } from "../api/wiki";
import { useApp } from "../app/context";
import { whenText } from "../status/words";
import { useAct } from "./useAct";
import type { Wiki } from "./useWikiState";
import { Trouble } from "./words";

/** Shown before the rest is folded. */
const SHOWN = 5;

export function FeedTop({ wiki, onAdd }: { wiki: Wiki; onAdd: () => void }) {
  const { token } = useApp().boot;
  const { state, error, retry, put } = wiki;
  const run = useAct();
  const running = state?.running;
  const waiting = state?.waiting ?? [];
  const more = waiting.length > SHOWN + 1 ? waiting.slice(SHOWN) : [];
  const first = waiting.slice(0, waiting.length - more.length);
  return (
    <section aria-label="Waiting">
      {error && <Trouble message={state ? "Could not refresh. This is the last answer." : error} retry={retry} />}
      {state?.problem && (
        <Trouble message={`${state.problem.message} (${whenText(state.problem.at, new Date())})`} />
      )}
      <p role="status">
        {running &&
          `Processing ${running.name}, ${running.total - running.done} left. It keeps going when the browser is closed.`}
      </p>
      {state && (
        <>
          <p className="muted">
            {state.waiting.length === 0 ? "Nothing waits." : `${state.waiting.length} waiting`}
          </p>
          {first.length > 0 && <Waiting items={first} label="What waits" />}
          {more.length > 0 && (
            <details>
              <summary>{more.length} more</summary>
              <Waiting items={more} label="More that waits" />
            </details>
          )}
        </>
      )}
      <div className="buttons">
        <button
          type="button"
          className="btn"
          aria-disabled={Boolean(running)}
          onClick={(e) => {
            if (!running) void run.act(e, async () => put(await runWiki(token)));
          }}
        >
          Process now
        </button>
        <button type="button" className="btn" onClick={onAdd}>
          Add
        </button>
      </div>
      {run.error && <Trouble message={run.error} />}
    </section>
  );
}

function Waiting({ items, label }: { items: WikiState["waiting"]; label: string }) {
  return (
    <ul className="wiki-waiting" aria-label={label}>
      {items.map(({ name, failed }, i) => (
        <li key={i}>
          {name}
          {failed && <span className="is-critical"> failed</span>}
        </li>
      ))}
    </ul>
  );
}
