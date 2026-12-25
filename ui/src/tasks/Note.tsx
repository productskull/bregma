// A task's note as formatted text. Outside text: no HTML, no pictures from the web.
import { createContext, useContext } from "react";
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

/** Only web addresses become links; anything else stays plain text. */
export const safeUrl = (url: string) => (/^https?:/i.test(url) ? url : "");

type Tick = (line: number, text: string, checked: boolean) => void;

const Line = createContext<number | null>(null);
const InLink = createContext(false);
const Ticking = createContext<{ lines: string[]; tick: Tick | null }>({ lines: [], tick: null });

function Box({ checked }: { checked?: boolean }) {
  const line = useContext(Line);
  const { lines, tick } = useContext(Ticking);
  const text = line === null ? "" : (lines[line] ?? "");
  const label = text.replace(/^\s*([-*+]|\d+[.)])\s+\[[ xX]\]\s*/, "");
  return (
    <input type="checkbox" checked={Boolean(checked)} aria-label={label || "Checkbox"}
      disabled={!tick || line === null}
      onChange={(event) => tick?.(line!, text, event.target.checked)} />
  );
}

function Link({ href, children }: { href: string | undefined; children: React.ReactNode }) {
  if (useContext(InLink) || !href) return <span>{children}</span>;
  return (
    <InLink.Provider value>
      <a href={href} target="_blank" rel="noopener noreferrer">
        {children}
      </a>
    </InLink.Provider>
  );
}

const components: Components = {
  a: ({ href, children }) => <Link href={href}>{children}</Link>,
  // A picture is never loaded: its words, as a link when it has a web address.
  img: ({ src, alt }) => <Link href={typeof src === "string" ? src : undefined}>{alt || "Picture"}</Link>,
  li: ({ node, children, className }) => {
    const start = node?.position?.start.line;
    return (
      <li className={className}>
        <Line.Provider value={start === undefined ? null : start - 1}>{children}</Line.Provider>
      </li>
    );
  },
  input: ({ checked }) => <Box checked={checked} />,
};

export function Note({ text, tick }: { text: string; tick: Tick | null }) {
  const lines = text.split("\n").map((line) => line.replace(/\r$/, ""));
  return (
    <Ticking.Provider value={{ lines, tick }}>
      <div className="note-text">
        <Markdown remarkPlugins={[remarkGfm]} urlTransform={safeUrl} skipHtml components={components}>
          {text}
        </Markdown>
      </div>
    </Ticking.Provider>
  );
}
