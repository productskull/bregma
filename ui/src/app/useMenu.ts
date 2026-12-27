import { useLayoutEffect, useState } from "react";

const KEY = "bregma-menu";

/** Storage can be turned off in a browser; then the menu is open each time. */
const remembered = () => {
  try {
    return localStorage.getItem(KEY) === "shut";
  } catch {
    return false;
  }
};

/** Whether the side menu is collapsed. It belongs to the screen, so this browser keeps it, not the workspace. */
export function useMenu() {
  const [shut, setShut] = useState(remembered);
  // On <html>, because the width of the menu is a token that other places use too.
  useLayoutEffect(() => {
    document.documentElement.dataset.menu = shut ? "shut" : "open";
  }, [shut]);
  const toggle = () => {
    setShut(!shut);
    try {
      localStorage.setItem(KEY, shut ? "open" : "shut");
    } catch {
      // Not remembered, still collapsed for now.
    }
  };
  return { shut, toggle };
}
