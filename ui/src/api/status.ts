import { request } from "./client";

export type JobState = "fine" | "late" | "failed" | "unknown";

export interface Problem {
  key: string;
  text: string;
  note: string;
  since: string | null;
  /** A command that helps, to copy. */
  fix: string;
}

export interface Job {
  id: string;
  name: string;
  state: JobState;
  last_run: string | null;
  model: string | null;
}

export interface Machine {
  name: string;
  written: string | null;
  version: string | null;
  jobs: Job[];
  sign_ins: { name: string; ok: boolean | null; until: string | null }[];
  newer: { model: string; newer: string; used_by: string[] }[];
  problems: Problem[];
}

export interface Status {
  version: string;
  problems: Problem[];
  machines: Machine[];
}

export const getStatus = (signal?: AbortSignal) => request<Status>("/status", { signal });
