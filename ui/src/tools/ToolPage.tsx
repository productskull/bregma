import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router";
import { getToolData, getTools, runTool, type Tool, type ToolsState } from "../api/tools";
import { useApp } from "../app/context";
import { PageHeading } from "../components/PageHeading";
import { Trouble } from "../wiki/words";
import { RUN_MS, useTools } from "./useTools";

const LOWEST = 200;
const HIGHEST = 20_000;

/** The page a tool brings. It lives in a frame that can reach nothing: what it wants, it asks for here. */
export function ToolPage() {
  const { id } = useParams();
  const { state, error, retry, put } = useTools();
  const tool = state?.tools.find((one) => one.id === id);
  return (
    <>
      <PageHeading title={tool?.name ?? "Tool"} />
      <p>
        <Link to={tool ? `/tools#${tool.id}` : "/tools"}>All tools</Link>
      </p>
      {error && <Trouble message={error} retry={retry} />}
      {!state && !error && <p className="muted">Loading</p>}
      {state && !tool?.page && <p className="empty">There is no such page.</p>}
      {tool?.page && tool.state === "ready" && <Framed key={tool.mark} tool={tool} onState={put} />}
      {tool?.page && tool.state !== "ready" && (
        <p>
          <Link to={`/tools#${tool.id}`}>{tool.problem || "It waits for your yes"}</Link>
        </p>
      )}
    </>
  );
}

const texts = (inputs: unknown) =>
  Object.fromEntries(
    Object.entries((inputs as Record<string, unknown> | undefined) ?? {}).map(([key, value]) => [
      key,
      String(value ?? ""),
    ]),
  );

function Framed({ tool, onState }: { tool: Tool; onState: (state: ToolsState) => void }) {
  const { token } = useApp().boot;
  const frame = useRef<HTMLIFrameElement>(null);
  const [height, setHeight] = useState(LOWEST);
  const { id } = tool;

  useEffect(() => {
    const mine = (state: ToolsState) => state.tools.find((one) => one.id === id);

    const run = async (inputs: unknown) => {
      let state = await runTool(id, texts(inputs), token);
      while (mine(state)?.running) {
        await new Promise((next) => setTimeout(next, RUN_MS));
        state = await getTools();
      }
      onState(state);
      const last = mine(state)?.last;
      if (!last?.ok) throw new Error(last?.why || "It did not work.");
      return last.card;
    };

    const answer = async (what: unknown, inputs: unknown) => {
      if (what === "run") return run(inputs);
      if (what === "last") return mine(await getTools())?.last?.card ?? null;
      if (what === "data") return (await getToolData(id)).data;
      throw new Error("A page can ask for run, last and data.");
    };

    const hear = async (event: MessageEvent) => {
      // the frame has no origin of its own, so the window it came from is what counts
      const from = frame.current?.contentWindow;
      const said = event.data as { bregma?: number; id?: number; ask?: unknown; inputs?: unknown; height?: unknown };
      if (!from || event.source !== from || said?.bregma !== 1) return;
      if (typeof said.height === "number") {
        return setHeight(Math.min(HIGHEST, Math.max(LOWEST, Math.ceil(said.height))));
      }
      try {
        from.postMessage({ bregma: 1, id: said.id, ok: true, answer: await answer(said.ask, said.inputs) }, "*");
      } catch (failure) {
        from.postMessage({ bregma: 1, id: said.id, ok: false, answer: (failure as Error).message }, "*");
      }
    };
    addEventListener("message", hear);
    return () => removeEventListener("message", hear);
  }, [id, token, onState]);

  const at = tool.last?.at;
  useEffect(() => {
    frame.current?.contentWindow?.postMessage({ bregma: 1, event: "changed" }, "*");
  }, [at]);

  return (
    <iframe
      ref={frame}
      className="tool-frame"
      title={tool.name}
      src={`/tool-page/${encodeURIComponent(id)}`}
      sandbox="allow-scripts allow-forms"
      style={{ height }}
    />
  );
}
