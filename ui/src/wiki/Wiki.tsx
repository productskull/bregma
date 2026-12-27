// The Wiki page. Dialogs and the source live here, so that no refresh can take them away.
import { useRef, useState } from "react";
import { useLocation, useParams, useSearchParams } from "react-router";
import type { Correction, WikiState } from "../api/wiki";
import { useApp } from "../app/context";
import { IconButton } from "../components/IconButton";
import { PageHeading } from "../components/PageHeading";
import { AddDialog, CorrectDialog } from "./Dialogs";
import { EntryList } from "./EntryList";
import { FeedTop } from "./FeedTop";
import { PagesList } from "./PagesList";
import { PageView } from "./PageView";
import { SourcePanel } from "./SourcePanel";
import { Tabs } from "./Tabs";
import { useWikiState } from "./useWikiState";
import { hasWiki } from "./words";

export function Wiki({ tab }: { tab: "feed" | "pages" }) {
  if (hasWiki(useApp().boot)) return <Ready tab={tab} />;
  return (
    <>
      <PageHeading title="Wiki" />
      <p className="empty">
        This workspace has no wiki folder yet, <code>bregma setup</code> makes it.
      </p>
    </>
  );
}

function Ready({ tab }: { tab: "feed" | "pages" }) {
  const wiki = useWikiState();
  const { pathname } = useLocation();
  const path = useParams()["*"];
  const [search, setSearch] = useSearchParams();
  const needs = search.get("needs") === "1";
  const [adding, setAdding] = useState(false);
  const [correcting, setCorrecting] = useState<Omit<Correction, "text"> | null>(null);
  const [source, setSource] = useState<{ id: string; at: string } | null>(null);
  const [sent, setSent] = useState<string | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  const open = source?.at === pathname ? source.id : null;

  const actions = {
    version: wiki.version,
    onChanged: wiki.retry,
    onState: wiki.put,
    onCorrect: (about: Omit<Correction, "text">) => {
      setSent(null);
      setCorrecting(about);
    },
    onSource: (id: string) => {
      opener.current = document.activeElement as HTMLElement | null;
      setSource({ id, at: pathname });
    },
  };
  const close = () => {
    setSource(null);
    opener.current?.focus();
  };
  const corrected = (state: WikiState) => {
    wiki.put(state);
    setSent(pathname);
  };

  return (
    <div className={open ? "wiki has-source" : "wiki"}>
      <div className="wiki-main">
        {tab === "pages" && path ? (
          <PageView key={path} path={path} {...actions} />
        ) : (
          <>
            <PageHeading title="Wiki" />
            <Tabs />
            {tab === "pages" ? (
              <PagesList version={wiki.version} />
            ) : (
              <>
                <FeedTop wiki={wiki} onAdd={() => setAdding(true)} />
                <div className="switch" role="group" aria-label="Show">
                  <button type="button" aria-pressed={!needs} onClick={() => setSearch({})}>
                    Everything
                  </button>
                  <button
                    type="button"
                    aria-pressed={needs}
                    onClick={() => setSearch({ needs: "1" })}
                  >
                    Needs you{wiki.state && wiki.state.needs > 0 ? ` (${wiki.state.needs})` : ""}
                  </button>
                </div>
                <EntryList
                  key={String(needs)}
                  needs={needs}
                  {...actions}
                  empty={needs ? "Nothing needs you." : "Nothing has been processed yet."}
                />
              </>
            )}
          </>
        )}
      </div>
      {open && <SourcePanel key={open} id={open} onClose={close} />}
      <div className="undo-place" role="status">
        {sent === pathname && (
          <div className="undo">
            Correction sent. The feed shows what changes.
            <IconButton icon="close" label="Close" bare onClick={() => setSent(null)} />
          </div>
        )}
      </div>
      {adding && <AddDialog onClose={() => setAdding(false)} onDone={wiki.put} />}
      {correcting && (
        <CorrectDialog {...correcting} onClose={() => setCorrecting(null)} onDone={corrected} />
      )}
    </div>
  );
}
