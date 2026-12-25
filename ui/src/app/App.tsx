import { useCallback, useEffect, useState } from "react";
import { getBootstrap, onSignedOut } from "../api/client";
import type { Bootstrap } from "../api/types";
import { AppContext } from "./context";
import { Frame } from "./Frame";
import { SignedOut } from "./SignedOut";
import { useThemeSaver } from "./useThemeSaver";

export function App() {
  const [boot, setBoot] = useState<Bootstrap | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [signedOut, setSignedOut] = useState(false);

  const load = useCallback(() => {
    setError(null);
    getBootstrap().then(setBoot, (failure: Error) => setError(failure.message));
  }, []);

  useEffect(() => onSignedOut(() => setSignedOut(true)), []);
  useEffect(load, [load]);

  if (signedOut) return <SignedOut />;
  if (boot) return <Ready boot={boot} />;
  return (
    <main className="plain">
      {error ? (
        <div className="alert" role="alert">
          <p>{error}</p>
          <button type="button" className="btn" onClick={load}>
            Try again
          </button>
        </div>
      ) : (
        <p className="muted" role="status">
          Loading
        </p>
      )}
    </main>
  );
}

function Ready({ boot }: { boot: Bootstrap }) {
  const saver = useThemeSaver(boot.theme, boot.token);
  return (
    <AppContext.Provider value={{ boot, ...saver }}>
      <Frame />
    </AppContext.Provider>
  );
}
