import { request, write } from "./client";

export interface SyncQuestion {
  id: string;
  name: string;
  title: string;
  /** A task field, `note`, `file` for the whole file, or the file's own word. */
  field: string;
  here: string;
  there: string;
  both: boolean;
}

export type Take = "here" | "there" | "both";

export interface SyncState {
  on: boolean;
  running: boolean;
  last: string | null;
  problem: { code: string; message: string; files: string[] } | null;
  questions: SyncQuestion[];
}

export const getSync = () => request<SyncState>("/sync");

export const startSync = (asked: boolean, token: string) =>
  request<SyncState>("/sync", write("POST", { asked }, token));

export const answerSync = (answers: { id: string; take: Take }[], token: string) =>
  request<SyncState>("/sync/answers", write("POST", { answers }, token));
