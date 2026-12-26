import { cards } from "../cards";
import { PageHeading } from "../components/PageHeading";
import { BehindNote } from "./BehindNote";

export function Home() {
  return (
    <>
      <PageHeading title="Home" />
      <BehindNote />
      <div className="cards">
        {cards.map(({ id, component: Card }) => (
          <Card key={id} />
        ))}
      </div>
    </>
  );
}
