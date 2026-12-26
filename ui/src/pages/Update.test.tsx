import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { deferred, failure, json, mockServer } from "../test/fixtures";
import { renderApp } from "../test/render";

const notes = "https://example.org/releases";
const answer = { newest: "1.3.0", newer: true, notes, installed: "tool" };
const button = () => screen.getByRole("button", { name: "Check for updates" });
const asked = (fetch: ReturnType<typeof mockServer>) =>
  fetch.mock.calls.filter(([url]) => url === "/api/v1/update/check");

describe("Check for updates", () => {
  it("asks only after a click, once, with the token", async () => {
    const open = deferred<Response>();
    const fetch = mockServer({ "/update/check": () => open.promise });
    await renderApp("/settings");
    expect(asked(fetch)).toHaveLength(0);
    fireEvent.click(button());
    fireEvent.click(button());
    expect(asked(fetch)).toHaveLength(1);
    expect(asked(fetch)[0]![1]).toMatchObject({
      method: "POST",
      headers: { "X-Bregma-Token": "test-token" },
    });
    open.resolve(json(answer));
    expect(await screen.findByText(/1\.3\.0 is out/)).toBeTruthy();
    expect(screen.getByText("bregma update")).toBeTruthy();
    expect(screen.getByRole("link", { name: "What is new" }).getAttribute("href")).toBe(notes);
  });

  it("says when there is nothing newer", async () => {
    mockServer({ "/update/check": () => json({ ...answer, newer: false }) });
    await renderApp("/settings");
    fireEvent.click(button());
    expect(await screen.findByText("This is the newest version.")).toBeTruthy();
    expect(screen.queryByText("bregma update")).toBeNull();
  });

  it("gives no command where it would not work", async () => {
    mockServer({ "/update/check": () => json({ ...answer, installed: "checkout" }) });
    await renderApp("/settings");
    fireEvent.click(button());
    expect(await screen.findByText(/runs from its source/)).toBeTruthy();
    expect(screen.queryByText("bregma update")).toBeNull();
  });

  it("explains a failure and can be tried again", async () => {
    let calls = 0;
    mockServer({
      "/update/check": () =>
        ++calls === 1 ? failure(502, "no_answer", "PyPI could not be reached.") : json(answer),
    });
    await renderApp("/settings");
    fireEvent.click(button());
    expect(await screen.findByText("PyPI could not be reached.")).toBeTruthy();
    fireEvent.click(button());
    expect(await screen.findByText(/1\.3\.0 is out/)).toBeTruthy();
    expect(screen.queryByText("PyPI could not be reached.")).toBeNull();
  });
});

describe("A workspace that is behind", () => {
  const command = "bregma setup /path/to/garden --update";

  it("shows one line on Home", async () => {
    mockServer({ "/setup": () => json({ behind: true, command }) });
    await renderApp("/");
    expect((await screen.findByText(command)).parentElement?.textContent).toContain(
      "Newer skills and templates are ready",
    );
  });

  it("is quiet otherwise", async () => {
    const fetch = mockServer({ "/setup": () => json({ behind: false, command }) });
    await renderApp("/");
    await waitFor(() =>
      expect(fetch.mock.calls.some(([url]) => url === "/api/v1/setup")).toBe(true),
    );
    expect(screen.queryByText(command)).toBeNull();
  });
});
