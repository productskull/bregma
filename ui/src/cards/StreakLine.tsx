import type { Streak, StreakDay } from "../api/types";

const NAMES = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"];
const MARKS: Record<StreakDay["how"], string> = { good: "✓", grew: "✗", quiet: "·", ahead: "" };
const WORDS: Record<StreakDay["how"], string> = {
  good: "counts: something closed, open tasks did not grow",
  grew: "breaks the streak: more open tasks than before",
  quiet: "quiet: nothing closed and no growth",
  ahead: "still to come",
};

/** The streak and this week, stated as facts. Nothing when it is switched off. */
export function StreakLine({ streak }: { streak?: Streak }) {
  if (!streak?.on) return null;
  if (streak.problem) return <p className="note">No streak: {streak.problem}</p>;
  const { streak: run = 0, week = [], closed_this_week: closed = 0 } = streak;
  return (
    <div className="streak">
      <p>
        Streak <strong>{run === 1 ? "1 day" : `${run} days`}</strong>, {closed} closed this week
      </p>
      <ol aria-label="This week">
        {week.map((one, i) => (
          <li key={one.day} className={`is-${one.how}`} title={`${NAMES[i]}: ${WORDS[one.how]}`}>
            <span>{NAMES[i]}</span>
            <span aria-hidden="true">{MARKS[one.how]}</span>
            <span className="sr-only">{WORDS[one.how]}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
