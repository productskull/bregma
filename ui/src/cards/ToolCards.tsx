import { Link } from "react-router";
import { useApp } from "../app/context";
import { hasTools } from "../tools/has";
import { Result } from "../tools/Result";
import { useTools } from "../tools/useTools";
import { Trouble } from "../wiki/words";

/** One card for each tool that wants to be on Home. */
export function ToolCards() {
  return hasTools(useApp().boot) ? <Cards /> : null;
}

function Cards() {
  const { state, error, retry } = useTools();
  if (!state) return error ? <Trouble message={`Tools: ${error}`} retry={retry} /> : null;
  return state.tools
    .filter((tool) => tool.home)
    .map((tool) => (
      <section key={tool.id} className="card is-short tool" aria-labelledby={`card-${tool.id}`}>
        <h2 className="card-title" id={`card-${tool.id}`}>
          <Link to={tool.page ? `/tools/${tool.id}` : `/tools#${tool.id}`}>{tool.last?.card?.title || tool.name}</Link>
        </h2>
        {tool.state === "broken" && <p className="is-critical">{tool.problem}</p>}
        {(tool.state === "new" || tool.state === "changed") && (
          <p>
            <Link to={`/tools#${tool.id}`}>Waits for your yes</Link>
          </p>
        )}
        <Result tool={tool} />
      </section>
    ));
}
