// One page as text, with its sources as small numbers and the entries that changed it.
import { useCallback, useState } from "react";
import { getPage, type WikiPage } from "../api/wiki";
import { PageHeading } from "../components/PageHeading";
import { useRefresh } from "../hooks/useRefresh";
import { dayText } from "../status/words";
import type { EntryActions } from "./Entry";
import { EntryList } from "./EntryList";
import { Tabs } from "./Tabs";
import { Line, plain, Trouble } from "./words";

interface Props extends Omit<EntryActions, "onEntry"> {
  path: string;
  version: number;
  onChanged: () => void;
}

export function PageView({ path, version, onChanged, ...actions }: Props) {
  const [own, setOwn] = useState(0);
  const load = useCallback((signal: AbortSignal) => getPage(path, signal), [path, version, own]);
  const { data, error, retry } = useRefresh(load);
  const changed = () => {
    setOwn((n) => n + 1);
    onChanged();
  };
  return (
    <>
      <PageHeading title={data?.title ?? "Page"} />
      <Tabs />
      {error && <Trouble message={error} retry={retry} />}
      {!data && !error && <p className="muted">Loading</p>}
      {data && <Body page={data} {...actions} />}
      <h2>Changes to this page</h2>
      <div className="page-changes">
        <EntryList
          {...actions}
          page={path}
          version={version}
          onChanged={changed}
          empty="Nothing in the feed changed this page."
        />
      </div>
    </>
  );
}

function Body({ page, onSource, onCorrect }: { page: WikiPage } & Pick<Props, "onSource" | "onCorrect">) {
  // Numbered in the order they first appear.
  const ids = [...new Set(page.sections.flatMap((s) => s.lines.flatMap((line) => line.sources)))];
  return (
    <>
      {page.as_of && <p className="note">As of {dayText(page.as_of)}</p>}
      {page.about && <p>{page.about}</p>}
      <button
        type="button"
        className="btn"
        onClick={() => onCorrect({ page: page.path, line: "" })}
      >
        Correct the page
      </button>
      {page.sections.map((section, i) => (
        <section key={i} aria-label={section.title || page.title}>
          {section.title && <h2>{section.title}</h2>}
          <ul className="page-lines">
            {section.lines.map((line, j) => (
              <li key={j}>
                <span>
                  <Line text={line.text} />
                </span>
                {line.sources.map((id) => {
                  const number = ids.indexOf(id) + 1;
                  const title = page.sources[id]?.title || id;
                  return (
                    <button
                      key={id}
                      type="button"
                      className="source-number"
                      aria-label={`Source ${number}, ${title}, for: ${plain(line.text)}`}
                      title={title}
                      onClick={() => onSource(id)}
                    >
                      {number}
                    </button>
                  );
                })}
                <button
                  type="button"
                  className="btn is-quiet"
                  aria-label={`Correct: ${plain(line.text)}`}
                  onClick={() => onCorrect({ page: page.path, line: line.text })}
                >
                  Correct
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}
