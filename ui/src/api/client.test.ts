import { describe, expect, it, vi } from "vitest";
import { bootstrap, failure, json, mockServer } from "../test/fixtures";
import { ApiError, getBootstrap, getTasksSummary, onSignedOut, putTheme } from "./client";

describe("client", () => {
  it("reads with the sign-in cookie", async () => {
    const fetch = mockServer();
    await expect(getBootstrap()).resolves.toEqual(bootstrap);
    expect(fetch).toHaveBeenCalledWith("/api/v1/bootstrap", { credentials: "same-origin" });
  });

  it("sends the token and JSON on PUT", async () => {
    const fetch = mockServer();
    await expect(putTheme(bootstrap.theme, "t-1")).resolves.toEqual(bootstrap.theme);
    expect(fetch.mock.calls[0]?.[1]).toMatchObject({
      method: "PUT",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-Bregma-Token": "t-1" },
      body: JSON.stringify(bootstrap.theme),
    });
  });

  it("throws the server's code and message", async () => {
    mockServer({ "/tasks/summary": () => failure(409, "damaged", "workspace.json is damaged.") });
    const error = await getTasksSummary().catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ code: "damaged", status: 409 });
    expect(error.message).toBe("workspace.json is damaged.");
  });

  it("tells listeners about a 401", async () => {
    mockServer({ "/bootstrap": () => failure(401, "signed_out", "Sign in.") });
    const listener = vi.fn();
    const stop = onSignedOut(listener);
    await expect(getBootstrap()).rejects.toMatchObject({ code: "signed_out" });
    expect(listener).toHaveBeenCalledOnce();
    stop();
  });

  it("copes with no answer and with an answer that is not JSON", async () => {
    mockServer({ "/bootstrap": () => Promise.reject(new TypeError("offline")) });
    await expect(getBootstrap()).rejects.toMatchObject({ code: "unreachable" });
    mockServer({ "/bootstrap": () => new Response("<html>", { status: 500 }) });
    await expect(getBootstrap()).rejects.toMatchObject({ code: "failed", status: 500 });
    mockServer({ "/bootstrap": () => json(null) });
    await expect(getBootstrap()).rejects.toMatchObject({ code: "failed" });
  });
});
