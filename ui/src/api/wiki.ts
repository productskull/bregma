import { request, write } from "./client";

export interface WikiState {
  folder: { path: string; exists: boolean };
  waiting: { name: string; failed: boolean }[];
  running: { name: string; done: number; total: number; since: string } | null;
  problem: { message: string; at: string } | null;
  last: string | null;
  needs: number;
  pages: number;
}

export interface WikiSourceInfo {
  id: string;
  title: string;
  date: string;
  from: string;
  link: string;
  kind: "document" | "correction" | "edit";
  name?: string;
}

export interface WikiChange {
  id: number;
  page: string;
  section: string;
  kind: "added" | "replaced" | "removed";
  old: string;
  new: string;
  quote: string;
  undone: boolean;
}

export interface WikiConflict {
  page: string;
  text: string;
  settled: boolean;
}

/** A line that a new version of its document no longer says. */
export interface WikiGone {
  page: string;
  line: string;
  quote: string;
  state: "open" | "kept" | "out";
}

export interface WikiPlace {
  name: string;
  link: string;
  answers: string;
  in_charge_of: string;
  state: "suggested" | "accepted" | "dismissed";
}

export interface WikiEntry {
  id: string;
  at: string;
  state: "done" | "failed" | "repeat";
  why: string;
  source: WikiSourceInfo;
  summary: string;
  changes: WikiChange[];
  not_taken: { page: string; line: string; why: string }[];
  left_out: { what: string; why: string }[];
  heard: { heard: string; meant: string }[];
  conflicts: WikiConflict[];
  places: WikiPlace[];
  /** Not there in older entries. */
  gone?: WikiGone[];
  seconds: number;
}

export interface WikiFeed {
  entries: WikiEntry[];
  more: boolean;
}

export interface FeedQuery {
  before?: string;
  needs?: boolean;
  page?: string;
  source?: string;
}

export interface WikiPageInfo {
  path: string;
  title: string;
  about: string;
  as_of: string;
  lines: number;
  hits: string[];
}

export interface WikiPage {
  path: string;
  title: string;
  about: string;
  as_of: string;
  sections: { title: string; lines: { text: string; sources: string[] }[] }[];
  sources: Record<string, WikiSourceInfo>;
}

export interface WikiSource {
  source: WikiSourceInfo;
  folder: string;
  text: string;
}

export interface NewSource {
  text: string;
  title: string;
  from: string;
  date: string;
  link: string;
}

export interface Correction {
  text: string;
  page: string;
  line: string;
}

const entry = (id: string) => `/wiki/feed/${encodeURIComponent(id)}`;

export const getWiki = (signal?: AbortSignal) => request<WikiState>("/wiki", { signal });

export const runWiki = (token: string) =>
  request<WikiState>("/wiki/run", write("POST", {}, token));

export const addSource = (body: NewSource, token: string) =>
  request<WikiState>("/wiki/add", write("POST", body, token));

export const correctWiki = (body: Correction, token: string) =>
  request<WikiState>("/wiki/correct", write("POST", body, token));

export function getFeed({ before, needs, page, source }: FeedQuery = {}, signal?: AbortSignal) {
  const query = new URLSearchParams();
  if (before) query.set("before", before);
  if (needs) query.set("needs", "1");
  if (page) query.set("page", page);
  if (source) query.set("source", source);
  const text = query.toString();
  return request<WikiFeed>(`/wiki/feed${text && `?${text}`}`, { signal });
}

/** `change` null takes back all of the entry. */
export const undoWiki = (id: string, change: number | null, token: string) =>
  request<WikiEntry>(`${entry(id)}/undo`, write("POST", { change }, token));

export const settleConflict = (id: string, conflict: number, token: string) =>
  request<WikiEntry>(`${entry(id)}/settle`, write("POST", { conflict }, token));

export const decideGone = (id: string, gone: number, keep: boolean, token: string) =>
  request<WikiEntry>(`${entry(id)}/gone`, write("POST", { gone, keep }, token));

export const takePlace = (id: string, place: number, take: boolean, token: string) =>
  request<WikiEntry>(`${entry(id)}/place`, write("POST", { place, take }, token));

export const runAgain = (id: string, token: string) =>
  request<WikiState>(`${entry(id)}/again`, write("POST", {}, token));

export const getPages = (q: string, signal?: AbortSignal) =>
  request<{ pages: WikiPageInfo[] }>(`/wiki/pages${q && `?${new URLSearchParams({ q })}`}`, {
    signal,
  });

export const getPage = (path: string, signal?: AbortSignal) =>
  request<WikiPage>(`/wiki/page?${new URLSearchParams({ path })}`, { signal });

export const getSource = (id: string, signal?: AbortSignal) =>
  request<WikiSource>(`/wiki/source?${new URLSearchParams({ id })}`, { signal });
