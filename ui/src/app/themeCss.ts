/** Loads /theme.css again and drops the old link once the new one is there, so nothing flashes. */
export function reloadThemeCss(): void {
  const links = [...document.querySelectorAll<HTMLLinkElement>('link[href^="/theme.css"]')];
  const next = document.createElement("link");
  next.rel = "stylesheet";
  next.href = `/theme.css?v=${Date.now()}`;
  next.onload = () => links.forEach((link) => link.remove());
  next.onerror = () => next.remove();
  const last = links.at(-1);
  if (last) last.after(next);
  else document.head.append(next);
}
