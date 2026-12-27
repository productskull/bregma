import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { place } from "./place";

/**
 * The name of the control under the pointer or with the keyboard focus, for everything that has
 * `data-tip`. There is one for the whole app, in the body and over all else, so that no row,
 * panel or scrolling part can cover it or cut it off. Not read aloud: the control has its name.
 */
export function Tip() {
  const [control, setControl] = useState<HTMLElement | null>(null);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const at = (event: Event) => (event.target as Element).closest?.<HTMLElement>("[data-tip]") ?? null;
    const show = (next: HTMLElement | null) =>
      setControl(next?.getAttribute("aria-expanded") === "true" ? null : next);
    const hide = () => setControl(null);
    const over = (event: PointerEvent) => {
      // A finger has no hover, and a held button means something is being dragged.
      if (event.pointerType !== "touch" && !event.buttons) show(at(event));
    };
    const focus = (event: FocusEvent) => {
      if ((event.target as Element).matches(":focus-visible")) show(at(event));
    };
    const listeners: [keyof DocumentEventMap, EventListener][] = [
      ["pointerover", over as EventListener],
      ["focusin", focus as EventListener],
      ["focusout", hide],
      ["pointerdown", hide],
      ["keydown", hide],
      ["scroll", hide],
    ];
    const root = document.documentElement;
    for (const [name, listener] of listeners) document.addEventListener(name, listener, true);
    root.addEventListener("pointerleave", hide);
    window.addEventListener("resize", hide);
    return () => {
      for (const [name, listener] of listeners) document.removeEventListener(name, listener, true);
      root.removeEventListener("pointerleave", hide);
      window.removeEventListener("resize", hide);
    };
  }, []);

  useLayoutEffect(() => {
    if (control && box.current) place(box.current, control, "right");
  }, [control]);

  if (!control?.isConnected) return null;
  return createPortal(
    <div className="tip" aria-hidden="true" ref={box}>
      <span>{control.dataset.tip}</span>
    </div>,
    document.body,
  );
}
