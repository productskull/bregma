import { useRef, useState, type MouseEvent } from "react";

/**
 * One write from a button, with its error to show beside it. The button may be gone afterwards,
 * so the focus goes to the nearest part around it that can take it.
 */
export function useAct() {
  const [error, setError] = useState<string | null>(null);
  const busy = useRef(false);

  const act = async (event: MouseEvent<HTMLElement>, call: () => Promise<void>) => {
    if (busy.current) return;
    busy.current = true;
    const button = event.currentTarget;
    const around = button.closest<HTMLElement>("li[tabindex], article[tabindex]");
    setError(null);
    try {
      await call();
      const at = document.activeElement;
      if (at === button || at === document.body) around?.focus();
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      busy.current = false;
    }
  };

  return { error, act };
}
