import { useEffect, useState, type FormEvent } from "react";
import { Link, useLocation } from "react-router";
import { allowTool, runTool, type Tool, type ToolInput, type ToolsState } from "../api/tools";
import { useApp } from "../app/context";
import { PageHeading } from "../components/PageHeading";
import { useAct } from "../wiki/useAct";
import { Trouble } from "../wiki/words";
import { Result } from "./Result";
import { useTools } from "./useTools";

export function Tools() {
  const { state, error, retry, put } = useTools();
  const { hash } = useLocation();
  const loaded = state !== null;
  useEffect(() => {
    if (loaded && hash) document.getElementById(hash.slice(1))?.scrollIntoView();
  }, [loaded, hash]);
  return (
    <>
      <PageHeading title="Tools" />
      <div className="tools">
        {error && (
          <Trouble message={state ? "Could not refresh. This is the last answer." : error} retry={retry} />
        )}
        {!state && !error && <p className="muted">Loading</p>}
        {state?.tools.length === 0 && (
          <p className="empty">
            No tools yet. Say to your agent in this folder: build a tool for Bregma that shows what I am
            waiting for.
          </p>
        )}
        {state?.tools.map((tool) => (
          <OneTool key={tool.id} tool={tool} onState={put} />
        ))}
      </div>
    </>
  );
}

interface Props {
  tool: Tool;
  onState: (state: ToolsState) => void;
}

function OneTool({ tool, onState }: Props) {
  const waits = tool.state === "new" || tool.state === "changed";
  return (
    <article className="entry tool" id={tool.id} tabIndex={-1} aria-labelledby={`tool-${tool.id}`}>
      <h2 id={`tool-${tool.id}`}>{tool.name}</h2>
      {tool.about && <p>{tool.about}</p>}
      {tool.state === "broken" && <p className="is-critical">{tool.problem}</p>}
      {tool.state === "skill" && <p className="note">Your agent fills this one.</p>}
      {waits && <Ask tool={tool} onState={onState} />}
      {tool.state === "ready" && tool.page && (
        <p>
          <Link to={`/tools/${tool.id}`}>Open: {tool.name}</Link>
        </p>
      )}
      {tool.state === "ready" && tool.run.length > 0 && <Start tool={tool} onState={onState} />}
      <Result tool={tool} />
    </article>
  );
}

/** The yes is for exactly the files that were there when this was shown. */
function Ask({ tool, onState }: Props) {
  const { token } = useApp().boot;
  const { error, act } = useAct();
  return (
    <div className="tool-ask">
      <p>
        {tool.state === "new"
          ? "This tool is new. It runs on your computer, with everything you may do."
          : "This tool was changed since you allowed it."}{" "}
        Allow it only if you know who wrote it.
      </p>
      <dl className="kv">
        <dt>Runs</dt>
        <dd>
          <code>{tool.run.join(" ") || "Only a page"}</code>
        </dd>
        <dt>In</dt>
        <dd>
          <code>{tool.folder}</code>
        </dd>
        <dt>Files</dt>
        <dd>{tool.files.join(", ")}</dd>
      </dl>
      <button
        type="button"
        className="btn"
        aria-label={`Allow: ${tool.name}`}
        onClick={(e) => act(e, async () => onState(await allowTool(tool.id, tool.mark, token)))}
      >
        Allow
      </button>
      {error && <Trouble message={error} />}
    </div>
  );
}

function Start({ tool, onState }: Props) {
  const { token } = useApp().boot;
  const [given, setGiven] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const value = (input: ToolInput) => given[input.id] ?? input.default;
  const start = async (event: FormEvent) => {
    event.preventDefault();
    if (busy || tool.running) return;
    setBusy(true);
    setError(null);
    try {
      const inputs = Object.fromEntries(tool.inputs.map((input) => [input.id, value(input)]));
      onState(await runTool(tool.id, inputs, token));
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className="tool-form" onSubmit={start}>
      {tool.inputs.length > 0 && (
        <div className="controls">
          {tool.inputs.map((input) => (
            <label key={input.id} className="control">
              {input.label}
              <Control
                input={input}
                value={value(input)}
                onValue={(text) => setGiven({ ...given, [input.id]: text })}
              />
            </label>
          ))}
        </div>
      )}
      <button
        type="submit"
        className="btn is-main"
        aria-label={`Run: ${tool.name}`}
        aria-disabled={busy || tool.running}
      >
        Run
      </button>
      {error && <Trouble message={error} />}
    </form>
  );
}

function Control(props: { input: ToolInput; value: string; onValue: (text: string) => void }) {
  const { input, value, onValue } = props;
  if (input.type === "choice") {
    return (
      <select value={value} required={input.needed} onChange={(e) => onValue(e.target.value)}>
        {!input.default && <option value="">None</option>}
        {input.choices.map((choice) => (
          <option key={choice}>{choice}</option>
        ))}
      </select>
    );
  }
  return (
    <input
      type={input.type}
      step={input.type === "number" ? "any" : undefined}
      value={value}
      required={input.needed}
      onChange={(e) => onValue(e.target.value)}
    />
  );
}
