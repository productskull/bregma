// One entry of the feed: what a source changed and what is left for the person.
import { useId } from "react";
import {
  decideGone,
  runAgain,
  settleConflict,
  takePlace,
  undoWiki,
  type Correction,
  type WikiChange,
  type WikiEntry,
  type WikiState,
} from "../api/wiki";
import { useApp } from "../app/context";
import { dayText, whenText } from "../status/words";
import { useAct } from "./useAct";
import { Address, Line, PageLink, plain, Trouble } from "./words";

export interface EntryActions {
  onEntry: (entry: WikiEntry) => void;
  onState: (state: WikiState) => void;
  onCorrect: (about: Omit<Correction, "text">) => void;
  onSource: (id: string) => void;
}

/** With `page` only what the entry did to that page. */
type Props = EntryActions & { entry: WikiEntry; page?: string };

export function Entry(props: Props) {
  const { entry, onSource } = props;
  const { source, state, changes } = entry;
  const id = useId();
  const title = source.title || source.name || source.id;
  const pages = props.page ? [props.page] : [...new Set(changes.map((change) => change.page))];
  return (
    <article className="entry" aria-labelledby={id} tabIndex={-1}>
      <h2 id={id}>
        {state === "failed" ? (
          title
        ) : (
          <button type="button" className="link" onClick={() => onSource(source.id)}>
            {title}
          </button>
        )}
      </h2>
      <p className="note">
        {[
          source.from && `From ${source.from}`,
          source.date ? `dated ${dayText(source.date)}` : "no date",
          `processed ${whenText(entry.at, new Date())}`,
        ]
          .filter(Boolean)
          .join(", ")}
      </p>
      {state === "failed" && <Failed {...props} title={title} />}
      {state === "repeat" && <p className="muted">The same file as before, nothing changed.</p>}
      {entry.summary && <p>{entry.summary}</p>}
      {pages.map((page) => (
        <section key={page} aria-label={`Changes in ${page}`}>
          {!props.page && (
            <h3>
              <PageLink path={page} />
            </h3>
          )}
          <ul className="wiki-list">
            {changes
              .filter((change) => change.page === page)
              .map((change) => (
                <Change key={change.id} {...props} change={change} />
              ))}
          </ul>
        </section>
      ))}
      {!props.page && (
        <>
          <Conflicts {...props} />
          <Dropped {...props} />
          <Places {...props} />
          <Rest entry={entry} />
          {changes.some((change) => !change.undone) && <UndoAll {...props} title={title} />}
        </>
      )}
    </article>
  );
}

function Failed({ entry, title, onState }: Props & { title: string }) {
  const { token } = useApp().boot;
  const { error, act } = useAct();
  return (
    <>
      <div className="alert">
        <p>Failed. {entry.why}</p>
        <button
          type="button"
          className="btn"
          aria-label={`Try again: ${title}`}
          onClick={(e) => act(e, async () => onState(await runAgain(entry.id, token)))}
        >
          Try again
        </button>
      </div>
      {error && <Trouble message={error} />}
    </>
  );
}

function Change({ entry, change, onEntry, onCorrect }: Props & { change: WikiChange }) {
  const { token } = useApp().boot;
  const { error, act } = useAct();
  const now = change.new || change.old;
  const line = change.undone ? change.old || change.new : now;
  return (
    <li tabIndex={-1} className={change.undone ? "change is-undone" : "change"}>
      <div className="change-words">
      {change.old && (
        <del>
          <span className="sr">Before: </span>
          <Line text={change.old} />
        </del>
      )}
      {change.new && (
        <p>
          <span className="sr">Now: </span>
          <Line text={change.new} />
        </p>
      )}
      {!change.new && <p className="note">Removed</p>}
      {change.quote && <blockquote>{change.quote}</blockquote>}
      </div>
      <div className="buttons">
        {change.undone ? (
          <strong className="note">Undone</strong>
        ) : (
          <button
            type="button"
            className="btn"
            aria-label={`Undo: ${plain(now)}`}
            onClick={(e) =>
              act(e, async () => onEntry(await undoWiki(entry.id, change.id, token)))
            }
          >
            Undo
          </button>
        )}
        <button
          type="button"
          className="btn is-quiet"
          aria-label={`Correct change: ${plain(line)}`}
          onClick={() => onCorrect({ page: change.page, line })}
        >
          Correct
        </button>
      </div>
      {error && <Trouble message={error} />}
    </li>
  );
}

function UndoAll({ entry, title, onEntry }: Props & { title: string }) {
  const { token } = useApp().boot;
  const { error, act } = useAct();
  return (
    <>
      <div className="buttons">
        <button
          type="button"
          className="btn"
          aria-label={`Undo all: ${title}`}
          onClick={(e) => act(e, async () => onEntry(await undoWiki(entry.id, null, token)))}
        >
          Undo all
        </button>
      </div>
      {error && <Trouble message={error} />}
    </>
  );
}

function Conflicts(props: Props) {
  const { conflicts } = props.entry;
  if (conflicts.length === 0) return null;
  return (
    <>
      <h3>To settle</h3>
      <ul className="wiki-list">
        {conflicts.map((_, index) => (
          <Conflict key={index} {...props} index={index} />
        ))}
      </ul>
    </>
  );
}

function Conflict({ entry, index, onEntry }: Props & { index: number }) {
  const { token } = useApp().boot;
  const { error, act } = useAct();
  const { page, text, settled } = entry.conflicts[index]!;
  return (
    <li tabIndex={-1}>
      <p>{text}</p>
      {page && <PageLink path={page} />}
      <div className="buttons">
        {settled ? (
          <span className="note">Settled</span>
        ) : (
          <button
            type="button"
            className="btn"
            aria-label={`Settle: ${text}`}
            onClick={(e) =>
              act(e, async () => onEntry(await settleConflict(entry.id, index, token)))
            }
          >
            Settle
          </button>
        )}
      </div>
      {error && <Trouble message={error} />}
    </li>
  );
}

function Dropped(props: Props) {
  const gone = props.entry.gone ?? [];
  if (gone.length === 0) return null;
  return (
    <>
      <h3>No longer in the document</h3>
      <ul className="wiki-list">
        {gone.map((_, index) => (
          <Gone key={index} {...props} index={index} />
        ))}
      </ul>
    </>
  );
}

function Gone({ entry, index, onEntry }: Props & { index: number }) {
  const { token } = useApp().boot;
  const { error, act } = useAct();
  const { page, line, state } = entry.gone![index]!;
  const button = (label: string, keep: boolean) => (
    <button
      type="button"
      className="btn"
      aria-label={`${label}: ${plain(line)}`}
      onClick={(e) => act(e, async () => onEntry(await decideGone(entry.id, index, keep, token)))}
    >
      {label}
    </button>
  );
  return (
    <li tabIndex={-1}>
      <p>
        <Line text={line} />
      </p>
      <PageLink path={page} />
      <div className="buttons">
        {state === "open" ? (
          <>
            {button("Keep", true)}
            {button("Take out", false)}
          </>
        ) : (
          <span className="note">{state === "kept" ? "Kept" : "Taken out"}</span>
        )}
      </div>
      {error && <Trouble message={error} />}
    </li>
  );
}

function Places(props: Props) {
  const { places } = props.entry;
  if (places.length === 0) return null;
  return (
    <>
      <h3>Suggested places</h3>
      <ul className="wiki-list">
        {places.map((_, index) => (
          <Place key={index} {...props} index={index} />
        ))}
      </ul>
    </>
  );
}

function Place({ entry, index, onEntry }: Props & { index: number }) {
  const { token } = useApp().boot;
  const { error, act } = useAct();
  const { name, link, answers, in_charge_of, state } = entry.places[index]!;
  const button = (label: string, take: boolean) => (
    <button
      type="button"
      className="btn"
      aria-label={`${label}: ${name}`}
      onClick={(e) => act(e, async () => onEntry(await takePlace(entry.id, index, take, token)))}
    >
      {label}
    </button>
  );
  return (
    <li tabIndex={-1}>
      <p>
        <strong>{name}</strong> {link && <Address url={link} />}
      </p>
      {answers && <p>Answers: {answers}</p>}
      {in_charge_of && <p>In charge of: {in_charge_of}</p>}
      <div className="buttons">
        {state === "suggested" ? (
          <>
            {button("Accept", true)}
            {button("Dismiss", false)}
          </>
        ) : (
          <span className="note">{state === "accepted" ? "Accepted" : "Dismissed"}</span>
        )}
      </div>
      {error && <Trouble message={error} />}
    </li>
  );
}

/** What was not taken, the words set right and, folded, what was left out. */
function Rest({ entry }: { entry: WikiEntry }) {
  const { not_taken, heard, left_out } = entry;
  return (
    <>
      {not_taken.length > 0 && (
        <>
          <h3>Not taken</h3>
          <ul className="wiki-list">
            {not_taken.map(({ page, line, why }, i) => (
              <li key={i}>
                {line && (
                  <p>
                    <Line text={line} />
                  </p>
                )}
                {page && <PageLink path={page} />}
                <p className="note">{why}</p>
              </li>
            ))}
          </ul>
        </>
      )}
      {heard.length > 0 && (
        <>
          <h3>Words set right</h3>
          <ul className="wiki-list">
            {heard.map((word, i) => (
              <li key={i}>
                "{word.heard}" read as "{word.meant}"
              </li>
            ))}
          </ul>
        </>
      )}
      {left_out.length > 0 && (
        <details>
          <summary>Left out ({left_out.length})</summary>
          <ul className="wiki-list">
            {left_out.map(({ what, why }, i) => (
              <li key={i}>
                {what} <span className="muted">{why}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  );
}
