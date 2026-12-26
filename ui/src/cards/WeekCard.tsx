import { useState } from "react";
import { Link } from "react-router";
import { checkOutcome, getWeek, type Outcome, type Week } from "../api/week";
import { useApp } from "../app/context";
import { useRefresh } from "../hooks/useRefresh";
import { STATUS_NAMES } from "../tasks/logic";
import { Line, Trouble } from "../wiki/words";

/** How far its tasks are, stated and not judged. */
export function progress({ tasks }: Pick<Outcome, "tasks">): string {
  if (tasks.length === 0) return "no tasks yet";
  const finished = tasks.filter((task) => task.status === "done").length;
  if (finished > 0) return `${finished} of ${tasks.length} ${tasks.length === 1 ? "task" : "tasks"} done`;
  return tasks.some((task) => task.status === "in-progress") ? "started" : "not started";
}

/** The outcomes of this week. Only there when the person works with weeks or goals. */
export function WeekCard() {
  const { boot } = useApp();
  const { data, put, retry } = useRefresh(getWeek);
  const [problem, setProblem] = useState<string | null>(null);
  if (!data?.used) return null;

  const tick = async ({ line, raw }: Outcome, done: boolean) => {
    setProblem(null);
    try {
      put(await checkOutcome({ version: data.version!, line, raw, done }, boot.token));
    } catch (failure) {
      setProblem(failure instanceof Error ? failure.message : "Something went wrong.");
      retry();
    }
  };
  return (
    <section className="card is-short" aria-labelledby="week-card">
      <h2 className="card-title" id="week-card">This week</h2>
      {problem && <Trouble message={problem} />}
      {data.outcomes.length === 0 ? <Nothing week={data} /> : (
        <ul className="outcomes">
          {data.outcomes.map((one) => (
            <li key={one.line}>
              <label>
                <input type="checkbox" checked={one.done}
                  onChange={(event) => void tick(one, event.target.checked)} />
                <span>
                  <Line text={one.text} />
                </span>
              </label>
              <Tasks one={one} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Nothing({ week }: { week: Week }) {
  return (
    <>
      <p>{week.file ? "This week's file names no outcomes" : "No outcomes for this week yet"}</p>
      <p className="note">Say "plan my week" to your agent.</p>
    </>
  );
}

function Tasks({ one }: { one: Outcome }) {
  const goal = one.goal && <span>goal: {one.goal}</span>;
  if (one.tasks.length === 0) {
    return (
      <p className="outcome-note">
        <span>{progress(one)}</span>
        {goal}
      </p>
    );
  }
  return (
    <details className="outcome-note">
      <summary>
        <span>{progress(one)}</span>
        {goal}
      </summary>
      <ul>
        {one.tasks.map(({ name, title, status }) => (
          <li key={name}>
            <Link to={`/tasks?view=all&task=${encodeURIComponent(name)}`}>{title}</Link>{" "}
            <span className="muted">{STATUS_NAMES[status]}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}
