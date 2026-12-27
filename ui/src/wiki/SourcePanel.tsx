// A source beside what rests on it.
import { useCallback, useEffect, useRef } from "react";
import { getSource } from "../api/wiki";
import { IconButton } from "../components/IconButton";
import { useRefresh } from "../hooks/useRefresh";
import { dayText } from "../status/words";
import { Address, Trouble } from "./words";

const KINDS = { document: "Document", correction: "Correction", edit: "Edit by hand" };

export function SourcePanel({ id, onClose }: { id: string; onClose: () => void }) {
  const load = useCallback((signal: AbortSignal) => getSource(id, signal), [id]);
  const { data, error, retry } = useRefresh(load);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);
  const source = data?.source;
  return (
    <aside
      className="details"
      aria-label="Source"
      onKeyDown={(event) => {
        if (event.key === "Escape") onClose();
      }}
    >
      <div className="details-head">
        <h2 ref={heading} tabIndex={-1}>
          {source ? source.title || source.name || source.id : "Source"}
        </h2>
        <IconButton icon="close" label="Close the source" bare onClick={onClose} />
      </div>
      {error && <Trouble message={error} retry={retry} />}
      {!data && !error && <p className="muted">Loading</p>}
      {data && source && (
        <>
          <dl className="kv">
            <dt>Kind</dt>
            <dd>{KINDS[source.kind]}</dd>
            {source.date && (
              <>
                <dt>Date</dt>
                <dd>{dayText(source.date)}</dd>
              </>
            )}
            {source.from && (
              <>
                <dt>From</dt>
                <dd>{source.from}</dd>
              </>
            )}
            {source.link && (
              <>
                <dt>Link</dt>
                <dd>
                  <Address url={source.link} />
                </dd>
              </>
            )}
            <dt>Folder</dt>
            <dd>
              <code>{data.folder}</code>
            </dd>
          </dl>
          <div className="source-text">{data.text}</div>
        </>
      )}
    </aside>
  );
}
