import { useCallback, useState } from "react";
import { Link } from "react-router";
import { getPages, type WikiPageInfo } from "../api/wiki";
import { useRefresh } from "../hooks/useRefresh";
import { dayText } from "../status/words";
import { Line, pageHref, Trouble } from "./words";

const folderOf = (path: string) => path.split("/").slice(0, -1).join("/");
const folderName = (folder: string) =>
  folder ? folder.charAt(0).toUpperCase() + folder.slice(1) : "General";

export function PagesList({ version }: { version: number }) {
  const [words, setWords] = useState("");
  const q = words.trim();
  const load = useCallback((signal: AbortSignal) => getPages(q, signal), [q, version]);
  const { data, error, retry } = useRefresh(load);
  const folders = [...new Set(data?.pages.map((page) => folderOf(page.path)))].sort();
  return (
    <>
      <input
        type="search"
        className="wiki-search"
        aria-label="Search the pages"
        placeholder="Search..."
        value={words}
        onChange={(e) => setWords(e.target.value)}
      />
      {error && <Trouble message={error} retry={retry} />}
      {!data && !error && <p className="muted">Loading</p>}
      {data?.pages.length === 0 && (
        <p className="empty">{q ? "No page holds all these words." : "No pages yet."}</p>
      )}
      {folders.map((folder) => (
        <section key={folder} aria-label={folderName(folder)}>
          <h2>{folderName(folder)}</h2>
          <ul className="wiki-list">
            {data?.pages
              .filter((page) => folderOf(page.path) === folder)
              .map((page) => <Item key={page.path} page={page} />)}
          </ul>
        </section>
      ))}
    </>
  );
}

function Item({ page }: { page: WikiPageInfo }) {
  return (
    <li>
      <Link to={pageHref(page.path)}>{page.title}</Link>
      {page.about && <p>{page.about}</p>}
      <p className="note">
        {page.as_of && `As of ${dayText(page.as_of)}, `}
        {page.lines} {page.lines === 1 ? "line" : "lines"}
      </p>
      {page.hits.length > 0 && (
        <ul className="hits">
          {page.hits.map((hit, i) => (
            <li key={i}>
              <Line text={hit} />
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}
