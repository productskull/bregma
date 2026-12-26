import { useCallback, useState } from "react";
import { getFeed, type WikiEntry, type WikiFeed } from "../api/wiki";
import { useRefresh } from "../hooks/useRefresh";
import { Entry, type EntryActions } from "./Entry";
import { Trouble } from "./words";

interface Props extends Omit<EntryActions, "onEntry"> {
  needs?: boolean;
  page?: string;
  version: number;
  /** After a write to one entry. */
  onChanged: () => void;
  empty: string;
}

/** The newest entries, and older ones on asking. All that is shown is loaded again together. */
export function EntryList({ needs, page, version, onChanged, empty, ...actions }: Props) {
  const [count, setCount] = useState(1);
  const load = useCallback(
    async (signal: AbortSignal) => {
      const all: WikiFeed = { entries: [], more: true };
      for (let n = 0; n < count && all.more; n++) {
        const before = all.entries.at(-1)?.id;
        const part = await getFeed({ needs, page, before }, signal);
        all.entries.push(...part.entries);
        all.more = part.more && part.entries.length > 0;
      }
      return all;
    },
    // `version` is not read: a new one asks for the same again.
    [needs, page, count, version],
  );
  const { data, error, retry, put } = useRefresh(load);

  const onEntry = (entry: WikiEntry) => {
    put((old) => old && { ...old, entries: old.entries.map((e) => (e.id === entry.id ? entry : e)) });
    onChanged();
  };

  return (
    <>
      {error && <Trouble message={error} retry={retry} />}
      {!data && !error && <p className="muted">Loading</p>}
      {data?.entries.length === 0 && <p className="empty">{empty}</p>}
      {data?.entries.map((entry) => (
        <Entry key={entry.id} entry={entry} page={page} {...actions} onEntry={onEntry} />
      ))}
      {data?.more && (
        <button type="button" className="btn" onClick={() => setCount(count + 1)}>
          Show older
        </button>
      )}
    </>
  );
}
