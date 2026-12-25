import { PageHeading } from "../components/PageHeading";

export function SignedOut() {
  return (
    <main className="plain">
      <PageHeading title="Signed out" />
      <p>This browser is not signed in.</p>
      <p>
        Run <code>bregma open</code> in a terminal to sign it in.
      </p>
    </main>
  );
}
