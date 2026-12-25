import { cards } from "../cards";
import { PageHeading } from "../components/PageHeading";

export function Home() {
  return (
    <>
      <PageHeading title="Home" />
      <div className="cards">
        {cards.map(({ id, component: Card }) => (
          <Card key={id} />
        ))}
      </div>
    </>
  );
}
