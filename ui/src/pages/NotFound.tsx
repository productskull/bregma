import { Link } from "react-router";
import { PageHeading } from "../components/PageHeading";

export function NotFound() {
  return (
    <>
      <PageHeading title="Page not found" />
      <p>
        <Link to="/">Go to Home</Link>
      </p>
    </>
  );
}
