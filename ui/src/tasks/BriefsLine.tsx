import type { Briefs } from "./useBriefs";

const some = (n: number, one: string, many: string) => (n ? [`${n} ${n === 1 ? one : many}`] : []);

/** On the Today view: prepare its tasks, and what came of it. */
export function BriefsLine({ briefs }: { briefs: Briefs }) {
  const { state, running, refused, start } = briefs;
  if (!state) return null;
  const { result, problem } = state;
  const said = result && !result.wanted
    ? [
        ...some(result.brief, "brief", "briefs"),
        ...some(result.clear, "task is clear without one", "tasks are clear without one"),
        ...some(result.ask, "question", "questions"),
        ...some(result.failed, "could not be prepared", "could not be prepared"),
      ].join(", ")
    : "";
  return (
    <>
      <div className="briefs-line">
        <button type="button" className="btn" disabled={running} onClick={() => void start(null)}>
          Prepare today
        </button>
        <span className="note" role="status">
          {state.running
            ? `Looking at the tasks, ${state.running.done} of ${state.running.total}`
            : said || "Short briefs for the tasks that need one"}
        </span>
      </div>
      {!running && (refused ?? problem?.message) && (
        <p className="alert" role="alert">{refused ?? problem?.message}</p>
      )}
    </>
  );
}
