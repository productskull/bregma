import { Link } from "react-router";
import { useApp } from "../app/context";
import { whenText } from "../status/words";
import { useWikiState } from "../wiki/useWikiState";
import { hasWiki, Trouble } from "../wiki/words";

/** Only there when the wiki is in use. */
export function WikiCard() {
  return hasWiki(useApp().boot) ? <Card /> : null;
}

function Card() {
  const { state, error, retry } = useWikiState();
  return (
    <section className="card is-short" aria-labelledby="wiki-card" aria-busy={!state && !error}>
      <h2 className="card-title" id="wiki-card">
        <Link to="/wiki">Wiki</Link>
      </h2>
      {error && (
        <Trouble message={state ? "Could not refresh. This is the last answer." : error} retry={retry} />
      )}
      {!state && !error && <p className="muted">Loading</p>}
      {state && (
        <>
          {state.problem && <p className="is-critical">{state.problem.message}</p>}
          {state.running && <p>Processing {state.running.name}</p>}
          <p>{state.waiting.length === 0 ? "Nothing waits" : `${state.waiting.length} waiting`}</p>
          <p>
            {state.needs === 0 ? (
              "Nothing needs you"
            ) : (
              <Link to="/wiki?needs=1">
                {state.needs} {state.needs === 1 ? "needs" : "need"} you
              </Link>
            )}
          </p>
          <p className="note">
            {state.last ? `Last run ${whenText(state.last, new Date())}` : "No run yet"}
          </p>
        </>
      )}
    </section>
  );
}
