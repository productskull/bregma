import { Fragment, useState } from "react";
import { getStatus, type Job, type Machine, type Problem, type Status } from "../api/status";
import { useApp } from "../app/context";
import { useRefresh } from "../hooks/useRefresh";
import { agoText, SyncLine, SyncTrouble } from "../tasks/SyncLine";
import { useSync } from "../tasks/useSync";
import { allProblems, dayText, headline, STATES, whenText } from "./words";

/** Healthy jobs shown before the rest is folded. */
const SHOWN = 5;

export function StatusPage() {
  const { boot } = useApp();
  const { data, error, retry } = useRefresh(getStatus);
  const sync = useSync(boot.token, retry);
  return (
    <>
      <SyncTrouble sync={sync} />
      {error && (
        <div className="alert" role="alert">
          <p>{data ? "Could not refresh. This is the last answer." : error}</p>
          <button type="button" className="btn" onClick={retry}>
            Try again
          </button>
        </div>
      )}
      {!data && !error && <p className="muted">Loading</p>}
      {data && <Overview status={data} />}
      <SyncLine sync={sync} />
    </>
  );
}

function Overview({ status }: { status: Status }) {
  const problems = allProblems(status);
  if (status.machines.length === 0 && problems.length === 0) {
    return <p className="empty">No machine is watched. It is set up in .bregma/workspace.json.</p>;
  }
  return (
    <>
      <h2 className="status-head">{headline(problems.length)}</h2>
      {status.problems.length > 0 && <Problems problems={status.problems} />}
      {status.machines.map((machine) => (
        <MachinePart key={machine.name} machine={machine} version={status.version} />
      ))}
    </>
  );
}

function MachinePart({ machine, version }: { machine: Machine; version: string }) {
  const { name, written, jobs, sign_ins, newer, problems } = machine;
  const wrong = jobs.filter((job) => job.state !== "fine");
  const fine = jobs.filter((job) => job.state === "fine");
  const more = fine.length - SHOWN > 1 ? fine.slice(SHOWN) : [];
  const shown = [...wrong, ...fine.slice(0, fine.length - more.length)];
  return (
    <section aria-label={name}>
      <p className="muted">
        {name}
        {written && `, as of ${agoText(written, Date.now())}`}
      </p>
      {problems.length > 0 && <Problems problems={problems} />}
      {shown.length > 0 && (
        <>
          <h3>Jobs</h3>
          <Jobs jobs={shown} label="Jobs" />
          {more.length > 0 && (
            <details className="status-more">
              <summary>{more.length} more, all fine</summary>
              <Jobs jobs={more} label="More jobs" />
            </details>
          )}
        </>
      )}
      {newer.length > 0 && (
        <>
          <h3>Newer models</h3>
          <ul className="status-list" aria-label="Newer models">
            {newer.map((one) => (
              <li key={one.model}>
                <span>
                  {one.model} <span className="muted">{one.used_by.join(", ")}</span>
                </span>
                <span className="status-end">{one.newer} is out</span>
              </li>
            ))}
          </ul>
        </>
      )}
      {written && (
        <>
          <h3>Sign-ins and versions</h3>
          <dl className="kv">
            {sign_ins.map((one) => (
              <Fragment key={one.name}>
                <dt>{one.name}</dt>
                <dd>{signInText(one)}</dd>
              </Fragment>
            ))}
            <dt>Bregma</dt>
            <dd>
              {version} here, {machine.version} there
            </dd>
          </dl>
        </>
      )}
    </section>
  );
}

function signInText({ ok, until }: Machine["sign_ins"][number]): string {
  if (ok === null) return "Unknown";
  if (!ok) return "Signed out";
  return until ? `Signed in until ${dayText(until)}` : "Signed in";
}

function Jobs({ jobs, label }: { jobs: Job[]; label: string }) {
  const now = new Date();
  return (
    <ul className="status-list" aria-label={label}>
      {jobs.map((job) => (
        <li key={job.id}>
          <span>
            {job.name} {job.model && <span className="muted">{job.model}</span>}
          </span>
          <span className="muted">{job.last_run ? whenText(job.last_run, now) : "not seen"}</span>
          <span className={job.state === "fine" ? "status-end" : "status-end is-critical"}>
            {STATES[job.state]}
          </span>
        </li>
      ))}
    </ul>
  );
}

function Problems({ problems }: { problems: Problem[] }) {
  return (
    <ul className="status-problems" aria-label="To look at">
      {problems.map((problem) => (
        <ProblemItem key={problem.key} problem={problem} />
      ))}
    </ul>
  );
}

function ProblemItem({ problem }: { problem: Problem }) {
  const [said, setSaid] = useState<string | null>(null);
  const { text, note, since, fix } = problem;
  const copy = () =>
    navigator.clipboard.writeText(fix).then(
      () => setSaid("Copied"),
      () => setSaid("Could not copy."),
    );
  return (
    <li>
      <strong>{text}</strong>
      {since && <p>Since {whenText(since, new Date())}</p>}
      {note && <p>{note}</p>}
      {fix && (
        <p className="status-fix">
          <code>{fix}</code>
          <button type="button" className="btn" onClick={() => void copy()}>
            Copy the command
          </button>
          <span role="status">{said}</span>
        </p>
      )}
    </li>
  );
}
