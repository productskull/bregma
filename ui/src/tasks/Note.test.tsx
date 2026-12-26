import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Note } from "./Note";
import { safeUrl } from "./safeUrl";

const show = (text: string, tick = vi.fn()) => ({
  ...render(<Note text={text} tick={tick} />),
  tick,
});

describe("note", () => {
  it("shows raw HTML as nothing", () => {
    const { container } = show('before <img src="x"> <script>bad()</script>\n\n<div>block</div>');
    expect(container.querySelector("img, script, .note-text div")).toBeNull();
    expect(container.textContent).toContain("before");
  });

  it("links only to web addresses, in a new tab", () => {
    show("[web](https://shop.invalid) [js](javascript:alert(1)) [file](file:///x) [rel](other.md)");
    const links = screen.getAllByRole("link");
    expect(links.map((a) => a.textContent)).toEqual(["web"]);
    expect(links[0]?.getAttribute("target")).toBe("_blank");
    expect(links[0]?.getAttribute("rel")).toBe("noopener noreferrer");
    expect(safeUrl("data:text/html,x")).toBe("");
  });

  it("loads no pictures and shows their words as a link", () => {
    const { container } = show("![a photo](https://pictures.invalid/a.png)");
    expect(container.querySelector("img")).toBeNull();
    expect(screen.getByRole("link", { name: "a photo" })).toBeTruthy();
  });

  it("keeps one link around a linked picture", () => {
    const { container } = show("[![p](https://a.invalid/p.png)](https://a.invalid)");
    expect(container.querySelectorAll("a")).toHaveLength(1);
  });

  it("ticks the line the checkbox is in", () => {
    const { tick } = show("## Steps\n\n- [x] one\n- [ ] two\n  - [ ] under two");
    fireEvent.click(screen.getByRole("checkbox", { name: "two" }));
    expect(tick).toHaveBeenCalledWith(3, "- [ ] two", true);
    fireEvent.click(screen.getByRole("checkbox", { name: "under two" }));
    expect(tick).toHaveBeenLastCalledWith(4, "  - [ ] under two", true);
  });

  it("cannot be ticked when the file cannot be changed", () => {
    render(<Note text="- [ ] one" tick={null} />);
    expect(screen.getByRole<HTMLInputElement>("checkbox").disabled).toBe(true);
  });
});
