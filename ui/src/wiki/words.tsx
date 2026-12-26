// Small helpers for showing the wiki. All its text is outside text and stays plain.
import { Link } from "react-router";
import type { Bootstrap } from "../api/types";
import { safeUrl } from "../tasks/safeUrl";

export const hasWiki = (boot: Bootstrap) =>
  boot.workspace.folders.some((folder) => folder.key === "wiki" && folder.exists);

export const pageHref = (path: string) =>
  `/wiki/pages/${path.split("/").map(encodeURIComponent).join("/")}`;

export const PageLink = ({ path }: { path: string }) => <Link to={pageHref(path)}>{path}</Link>;

const BOLD = /\*\*(.+?)\*\*/g;

/** A line without its bold marks, for the name of a button. */
export const plain = (line: string) => line.replace(BOLD, "$1");

/** A line of a page: plain text, only **bold** is shown as bold. */
export const Line = ({ text }: { text: string }) =>
  text.split(BOLD).map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part));

/** A web address as a link, anything else as text. */
export function Address({ url }: { url: string }) {
  if (!safeUrl(url)) return <span>{url}</span>;
  return (
    <a href={url} target="_blank" rel="noopener noreferrer">
      {url}
    </a>
  );
}

export function Trouble({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div className="alert" role="alert">
      <p>{message}</p>
      {retry && (
        <button type="button" className="btn" onClick={retry}>
          Try again
        </button>
      )}
    </div>
  );
}
