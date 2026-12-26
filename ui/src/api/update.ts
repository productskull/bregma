import { request, write } from "./client";

export interface SetupState {
  /** This Bregma has newer skills or templates than the workspace. */
  behind: boolean;
  command: string;
}

export interface UpdateAnswer {
  newest: string;
  newer: boolean;
  /** Where to read what is new. A fixed address of the server's own. */
  notes: string;
  installed: "tool" | "checkout" | "other";
}

export const getSetup = (signal?: AbortSignal) => request<SetupState>("/setup", { signal });

/** Asks PyPI, so it is only ever called by a click. */
export const checkForUpdates = (token: string) =>
  request<UpdateAnswer>("/update/check", write("POST", {}, token));
