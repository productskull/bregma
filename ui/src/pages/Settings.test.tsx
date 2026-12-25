import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Theme } from "../api/types";
import { bootstrap, deferred, failure, json, mockServer } from "../test/fixtures";
import { renderApp } from "../test/render";

const radio = (name: string) => screen.getByRole<HTMLInputElement>("radio", { name });
const sent = (fetch: ReturnType<typeof mockServer>): Theme[] =>
  fetch.mock.calls
    .filter(([url]) => url === "/api/v1/theme")
    .map(([, init]) => JSON.parse(String(init?.body)));
const themeLinks = () => document.querySelectorAll('link[href^="/theme.css"]');

describe("Settings", () => {
  it("shows the workspace, its folders and any problems", async () => {
    mockServer({
      "/bootstrap": () => json({ ...bootstrap, problems: ["The theme was ignored."] }),
    });
    await renderApp("/settings");
    expect(screen.getByText("/path/to/garden")).toBeTruthy();
    expect(screen.getByText("beds").parentElement?.textContent).toBe("beds found");
    expect(screen.getByText("notes").parentElement?.textContent).toBe("notes missing");
    expect(screen.getByText("The theme was ignored.")).toBeTruthy();
    expect(radio("Skull green").checked).toBe(false);
  });

  it("saves quick changes one after the other, in order", async () => {
    const first = deferred<Response>();
    let calls = 0;
    const fetch = mockServer({
      "/theme": (init) => (++calls === 1 ? first.promise : json(JSON.parse(String(init.body)))),
    });
    await renderApp("/settings");
    fireEvent.click(radio("Dark"));
    fireEvent.click(radio("Compact"));
    expect(radio("Compact").checked).toBe(true);
    await waitFor(() => expect(sent(fetch)).toHaveLength(1));
    first.resolve(json(sent(fetch)[0]));
    await waitFor(() => expect(sent(fetch)).toHaveLength(2));
    expect(sent(fetch)[1]).toMatchObject({ mode: "dark", density: "compact" });
    await waitFor(() => expect(document.documentElement.dataset.density).toBe("compact"));
  });

  it("swaps the theme stylesheet after a save", async () => {
    const link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = "/theme.css";
    document.head.append(link);
    mockServer();
    await renderApp("/settings");
    fireEvent.click(radio("125%"));
    await waitFor(() => expect(themeLinks()).toHaveLength(2));
    fireEvent.load(themeLinks()[1]!);
    expect(themeLinks()).toHaveLength(1);
    expect(themeLinks()[0]?.getAttribute("href")).toMatch(/^\/theme\.css\?v=\d+$/);
  });

  it("keeps the choice and explains when saving fails", async () => {
    mockServer({ "/theme": () => failure(409, "damaged", "workspace.json is damaged.") });
    await renderApp("/settings");
    fireEvent.click(radio("Light"));
    expect((await screen.findByRole("alert")).textContent).toContain("workspace.json is damaged.");
    expect(radio("Light").checked).toBe(true);
    expect(themeLinks()).toHaveLength(0);
  });

  it("saves a custom hue on Enter or blur, and only a whole number", async () => {
    const fetch = mockServer();
    await renderApp("/settings");
    fireEvent.click(radio("Custom hue"));
    await waitFor(() => expect(sent(fetch)[0]).toMatchObject({ base: "custom", hue: 250 }));
    const field = screen.getByLabelText("Hue, 0 to 359");
    fireEvent.change(field, { target: { value: "400" } });
    fireEvent.keyDown(field, { key: "Enter" });
    expect(screen.getByRole("alert").textContent).toContain("whole number");
    fireEvent.change(field, { target: { value: "120" } });
    expect(sent(fetch)).toHaveLength(1);
    fireEvent.blur(field);
    await waitFor(() => expect(sent(fetch)[1]).toMatchObject({ hue: 120 }));
    fireEvent.click(radio("Slate"));
    await waitFor(() => expect(sent(fetch)[2]).toMatchObject({ base: "slate", hue: null }));
  });
});
