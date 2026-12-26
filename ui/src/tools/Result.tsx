// What a tool said last.
import type { Tool } from "../api/tools";
import { CardView } from "../components/CardView";
import { whenText } from "../status/words";

export function Result({ tool }: { tool: Tool }) {
  const { last, running } = tool;
  return (
    <div aria-busy={running}>
      {running && <p role="status">Running</p>}
      {last && !last.ok && <p className="is-critical">It did not work: {last.why}</p>}
      {last?.card && <CardView card={last.card} />}
      <p className="note">
        {last ? `${last.ok ? "As of " : "Last try "}${whenText(last.at, new Date())}` : "Not run yet"}
      </p>
    </div>
  );
}
