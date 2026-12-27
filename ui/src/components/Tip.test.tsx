import { act, fireEvent, render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { IconButton } from "./IconButton";
import { Popover } from "./Popover";
import { Tip } from "./Tip";

const tip = () => document.querySelector(".tip")?.textContent ?? null;

function setup() {
  render(
    <>
      <div data-testid="row">
        <IconButton icon="done" label="Done" />
        <Popover icon="more" name="More for Rake" tip="More">
          {() => <p>Inside</p>}
        </Popover>
      </div>
      <Tip />
    </>,
  );
  return { done: screen.getByLabelText("Done"), more: screen.getByLabelText("More for Rake") };
}

it("shows one name at a time, in the body and not in the row", () => {
  const { done, more } = setup();
  expect(tip()).toBeNull();
  fireEvent.pointerOver(done.querySelector("svg")!);
  expect(tip()).toBe("Done");
  expect(document.querySelector(".tip")!.parentElement).toBe(document.body);
  fireEvent.pointerOver(more);
  expect(tip()).toBe("More");
  expect(document.querySelectorAll(".tip")).toHaveLength(1);
  fireEvent.pointerOver(screen.getByTestId("row"));
  expect(tip()).toBeNull();
});

it("goes when the control is pressed, and stays away while its menu is open", () => {
  const { more } = setup();
  fireEvent.pointerOver(more);
  fireEvent.pointerDown(more);
  expect(tip()).toBeNull();
  fireEvent.click(more);
  fireEvent.pointerOver(more);
  expect(tip()).toBeNull();
});

it("goes on scrolling and does not show while something is dragged", () => {
  const { done } = setup();
  fireEvent.pointerOver(done);
  fireEvent.scroll(document);
  expect(tip()).toBeNull();
  fireEvent.pointerOver(done, { buttons: 1 });
  expect(tip()).toBeNull();
});

it("shows the name on keyboard focus", () => {
  const { done } = setup();
  act(() => done.focus());
  expect(tip()).toBeNull();
  act(() => done.blur());
  // Only a pressed key makes it a keyboard focus.
  fireEvent.keyDown(document.body, { key: "Tab" });
  act(() => done.focus());
  expect(tip()).toBe("Done");
  act(() => done.blur());
  expect(tip()).toBeNull();
});
