/**
 * Puts a fixed box under a control, or over it where there is no room below, and keeps it inside
 * the window. `side` is the edge the two share.
 */
export function place(box: HTMLElement, control: Element, side: "left" | "right") {
  const from = control.getBoundingClientRect();
  // The theme's zoom scales what is set here but not what is measured.
  const zoom = (document.documentElement as { currentCSSZoom?: number }).currentCSSZoom ?? 1;
  const wide = window.innerWidth / zoom;
  const high = window.innerHeight / zoom;
  const start = side === "left" ? from.left / zoom : from.right / zoom - box.offsetWidth;
  const left = Math.max(0, Math.min(start, wide - box.offsetWidth));
  const below = from.bottom / zoom + box.offsetHeight <= high;
  const top = below ? from.bottom / zoom : Math.max(0, from.top / zoom - box.offsetHeight);
  box.style.left = `${left}px`;
  box.style.top = `${top}px`;
}
