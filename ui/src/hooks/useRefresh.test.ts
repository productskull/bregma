import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { deferred } from "../test/fixtures";
import { GIVE_UP_MS, REFRESH_MS, useRefresh } from "./useRefresh";

function setup() {
  const requests: ReturnType<typeof deferred<number>>[] = [];
  const load = vi.fn(() => {
    requests.push(deferred<number>());
    return requests.at(-1)!.promise;
  });
  const hook = renderHook(() => useRefresh(load));
  const answer = (index: number, value: number) =>
    act(async () => requests[index]!.resolve(value));
  return { ...hook, load, requests, answer };
}

const pass = (ms: number) => act(async () => void vi.advanceTimersByTime(ms));
const fire = (target: EventTarget, name: string) =>
  act(async () => void target.dispatchEvent(new Event(name)));
const visibility = (state: string) =>
  vi.spyOn(document, "visibilityState", "get").mockReturnValue(state as DocumentVisibilityState);

describe("useRefresh", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    visibility("visible");
  });

  it("loads at once, every 30 s, on focus and on becoming visible", async () => {
    const { load, answer } = setup();
    expect(load).toHaveBeenCalledTimes(1);
    await answer(0, 1);
    await pass(REFRESH_MS);
    expect(load).toHaveBeenCalledTimes(2);
    await answer(1, 2);
    await fire(window, "focus");
    await answer(2, 3);
    await fire(document, "visibilitychange");
    expect(load).toHaveBeenCalledTimes(4);
  });

  it("does not poll while hidden", async () => {
    const { load, answer } = setup();
    await answer(0, 1);
    visibility("hidden");
    await pass(REFRESH_MS * 3);
    await fire(document, "visibilitychange");
    expect(load).toHaveBeenCalledTimes(1);
  });

  it("never overlaps requests", async () => {
    const { load } = setup();
    await fire(window, "focus");
    await fire(document, "visibilitychange");
    expect(load).toHaveBeenCalledTimes(1);
  });

  it("gives up a hung request and ignores its late answer", async () => {
    const { result, load, answer } = setup();
    await pass(GIVE_UP_MS);
    await fire(window, "focus");
    expect(load).toHaveBeenCalledTimes(2);
    await answer(1, 2);
    await answer(0, 1);
    expect(result.current.data).toBe(2);
  });

  it("keeps the last answer when a refresh fails", async () => {
    const { result, requests, answer } = setup();
    await answer(0, 1);
    await act(async () => result.current.retry());
    await act(async () => requests[1]!.reject(new Error("Broke.")));
    expect(result.current).toMatchObject({ data: 1, error: "Broke." });
  });

  it("stops when unmounted", async () => {
    const { load, answer, unmount } = setup();
    await answer(0, 1);
    unmount();
    await pass(REFRESH_MS);
    await fire(window, "focus");
    expect(load).toHaveBeenCalledTimes(1);
  });
});
