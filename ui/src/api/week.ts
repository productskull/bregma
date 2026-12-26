import type { Status } from "./taskTypes";
import { request, write } from "./client";

export interface Outcome {
  /** Its line in the file and the text of it, given back to tick it. */
  line: number;
  raw: string;
  text: string;
  goal: string;
  done: boolean;
  tasks: { name: string; title: string; status: Status }[];
  /** Named below the outcome, but not found. */
  gone: number;
}

export interface Week {
  /** "2026-W52" */
  week: string;
  /** Whether the person works with weeks or goals at all. */
  used: boolean;
  file: string | null;
  version: string | null;
  outcomes: Outcome[];
}

export const getWeek = (signal?: AbortSignal) => request<Week>("/week", { signal });

export const checkOutcome = (
  body: { version: string; line: number; raw: string; done: boolean },
  token: string,
) => request<Week>("/week/check", write("POST", body, token));
