import { useContext, useEffect } from "react";
import { AppContext } from "../app/context";

/** The page's h1. Also sets the document title to "<page> · <workspace name>". */
export function PageHeading({ title }: { title: string }) {
  const name = useContext(AppContext)?.boot.workspace.name ?? "Bregma";
  useEffect(() => {
    document.title = `${title} · ${name}`;
  }, [title, name]);
  return <h1 tabIndex={-1}>{title}</h1>;
}
