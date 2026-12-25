import { request, write } from "./client";
import type { Changed, Task, TaskDetail, TaskFields, TaskList, View, Views } from "./taskTypes";

const file = (name: string) => `/tasks/${encodeURIComponent(name)}`;

export const getTasks = (signal?: AbortSignal) => request<TaskList>("/tasks", { signal });

export const getTask = (name: string, signal?: AbortSignal) =>
  request<TaskDetail>(file(name), { signal });

export const addTask = (fields: TaskFields & { title: string }, token: string) =>
  request<Changed>("/tasks", write("POST", fields, token));

export const changeTask = (
  name: string,
  body: { version: string; set?: TaskFields; note?: string },
  token: string,
) => request<Changed>(file(name), write("PATCH", body, token));

export const tickCheck = (
  name: string,
  body: { version: string; line: number; text: string; checked: boolean },
  token: string,
) => request<Changed>(`${file(name)}/check`, write("POST", body, token));

export const undoChange = (id: string, token: string) =>
  request<{ task: Task | null }>(`/undo/${encodeURIComponent(id)}`, write("POST", {}, token));

export const putOrder = (
  body: { name: string; above: string[]; before: string | null },
  token: string,
) => request<{ order: string[] }>("/tasks/order", write("PUT", body, token));

export const getViews = () => request<Views>("/views");

export const putViews = (version: string, views: View[], token: string) =>
  request<Views>("/views", write("PUT", { version, views }, token));
