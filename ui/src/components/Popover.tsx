import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

interface Props {
  label: ReactNode;
  /** The name of the button when the label alone does not say it. */
  name?: string;
  className?: string;
  children: (close: () => void) => ReactNode;
}

/** A button with a small panel under it. Esc and a click elsewhere close it. */
export function Popover({ label, name, className = "btn", children }: Props) {
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const id = useId();

  const close = () => {
    setOpen(false);
    button.current?.focus();
  };

  useLayoutEffect(() => {
    if (!open) return;
    // Fixed, so that no scrolling row can cut it off; kept inside the window.
    const fit = () => {
      const from = button.current!.getBoundingClientRect();
      const box = panel.current!;
      // The theme's zoom scales what is set here but not what is measured.
      const zoom = (document.documentElement as { currentCSSZoom?: number }).currentCSSZoom ?? 1;
      const wide = window.innerWidth / zoom;
      const high = window.innerHeight / zoom;
      const left = Math.max(0, Math.min(from.left / zoom, wide - box.offsetWidth));
      const below = from.bottom / zoom + box.offsetHeight <= high;
      const top = below ? from.bottom / zoom : Math.max(0, from.top / zoom - box.offsetHeight);
      box.style.left = `${left}px`;
      box.style.top = `${top}px`;
    };
    fit();
    panel.current?.querySelector<HTMLElement>("input, select, button")?.focus();
    window.addEventListener("resize", fit);
    window.addEventListener("scroll", fit, true);
    return () => {
      window.removeEventListener("resize", fit);
      window.removeEventListener("scroll", fit, true);
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const outside = (event: Event) => {
      const at = event.target as Node;
      if (!at.isConnected) return;
      if (!panel.current?.contains(at) && !button.current?.contains(at)) setOpen(false);
    };
    document.addEventListener("click", outside, true);
    return () => document.removeEventListener("click", outside, true);
  }, [open]);

  return (
    <>
      <button
        type="button"
        ref={button}
        className={className}
        aria-label={name}
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        onClick={() => setOpen(!open)}
      >
        {label}
      </button>
      {open &&
        // In the body, so that nothing around the button can move or clip it.
        createPortal(
          <div
            className="pop"
            id={id}
            ref={panel}
            tabIndex={-1}
            onMouseDown={(event) => event.stopPropagation()}
            onTouchStart={(event) => event.stopPropagation()}
            onKeyDown={(event) => {
              event.stopPropagation();
              if (event.key === "Escape") close();
            }}
          >
            {children(close)}
          </div>,
          document.body,
        )}
    </>
  );
}
