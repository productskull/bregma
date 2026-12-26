import { Link } from "react-router";
import { getTasksSummary } from "../api/client";
import type { TasksSummary } from "../api/types";
import { BarList } from "../components/BarList";
import { Stat } from "../components/Stat";
import { useRefresh } from "../hooks/useRefresh";
import { StreakLine } from "./StreakLine";

export function TasksOverview() {
  const { data, error, retry } = useRefresh(getTasksSummary);
  return (
    <section className="card" aria-labelledby="tasks-overview" aria-busy={!data && !error}>
      <h2 className="card-title" id="tasks-overview">
        <Link to="/tasks">Tasks</Link>
      </h2>
      {error && (
        <div className="alert" role="status">
          <p>{data ? "Could not refresh. These are the last numbers." : error}</p>
          <button type="button" className="btn" onClick={retry}>
            Try again
          </button>
        </div>
      )}
      {data && <Summary summary={data} />}
      {!data && !error && <p className="muted">Loading</p>}
    </section>
  );
}

const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

function Summary({ summary }: { summary: TasksSummary }) {
  if (!summary.folder.exists) {
    return <p className="empty">No tasks folder found in this workspace.</p>;
  }
  const { open, overdue, due_soon, waiting, untriaged, due, bad_dates, unreadable } = summary;
  const bar = (label: string, value: number, critical = false) => ({
    label,
    value,
    critical,
    title: `${value} of ${count(open, "open task", "open tasks")} (${Math.round((value / open) * 100)}%)`,
  });
  return (
    <>
      {open === 0 ? (
        <p className="empty">No open tasks</p>
      ) : (
        <>
          <dl className="stats">
            <Stat label="Open" value={open} />
            <Stat label="Overdue" value={overdue} critical={overdue > 0} />
            <Stat label="Due in 7 days" value={due_soon} />
            <Stat label="Waiting" value={waiting} />
          </dl>
          <BarList
            caption="When open tasks come up"
            items={[
              bar("Overdue", due.overdue, true),
              bar("Today", due.today),
              bar("Next 7 days", due.week),
              bar("Later", due.later),
              bar("No date", due.none),
            ]}
          />
        </>
      )}
      <StreakLine streak={summary.streak} />
      {untriaged > 0 && (
        <p className="triage-line">
          <Link to="/tasks?view=triage&focus=triage">{untriaged} to triage</Link>
        </p>
      )}
      {bad_dates > 0 && (
        <p className="note">
          {count(bad_dates, "date", "dates")} could not be read and counted as No date.
        </p>
      )}
      {unreadable > 0 && (
        <p className="note">{count(unreadable, "file", "files")} could not be read and skipped.</p>
      )}
    </>
  );
}
