// Dates and counts as the Status page and its card say them.
import type { JobState, Problem, Status } from "../api/status";

export const STATES: Record<JobState, string> = {
  fine: "Fine",
  late: "Late",
  failed: "Failed",
  unknown: "Unknown",
};

const two = (n: number) => String(n).padStart(2, "0");
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

/** "today 07:00", "Mon 21.12. 08:05" within a week, "01.12.2026" before that. */
export function whenText(iso: string, now: Date): string {
  const at = new Date(iso);
  const time = `${two(at.getHours())}:${two(at.getMinutes())}`;
  const midnight = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const days = Math.round((midnight(now) - midnight(at)) / 86_400_000);
  if (days === 0) return `today ${time}`;
  if (days === 1) return `yesterday ${time}`;
  const date = `${two(at.getDate())}.${two(at.getMonth() + 1)}.`;
  return days > 1 && days < 7 ? `${DAYS[at.getDay()]} ${date} ${time}` : `${date}${at.getFullYear()}`;
}

/** A plain day such as 2027-01-22 as 22.01.2027. */
export const dayText = (day: string) => day.split("-").reverse().join(".");

export const allProblems = (status: Status): Problem[] => [
  ...status.problems,
  ...status.machines.flatMap((machine) => machine.problems),
];

export const headline = (count: number) =>
  count === 0 ? "All fine" : `${count} ${count === 1 ? "thing" : "things"} to look at`;
