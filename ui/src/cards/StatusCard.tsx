import { Link } from "react-router";
import { getStatus } from "../api/status";
import { useRefresh } from "../hooks/useRefresh";
import { allProblems, whenText } from "../status/words";

const LINES = 3;

/** Only there when something needs the person. */
export function StatusCard() {
  const { data } = useRefresh(getStatus);
  const problems = data ? allProblems(data) : [];
  if (problems.length === 0) return null;
  const more = problems.length - LINES;
  return (
    <section className="card is-short" aria-labelledby="status-card">
      <h2 className="card-title" id="status-card">
        <Link to="/settings/status">Status</Link>
      </h2>
      <ul className="status-lines">
        {problems.slice(0, LINES).map(({ key, text, since }, index) => (
          <li key={`${index} ${key}`}>
            {text}
            {since && <span className="muted"> since {whenText(since, new Date())}</span>}
          </li>
        ))}
      </ul>
      {more > 0 && <p className="note">{more} more</p>}
    </section>
  );
}
