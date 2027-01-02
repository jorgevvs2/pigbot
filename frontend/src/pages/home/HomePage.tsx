import { useRef, useState } from "react";
import { Link } from "react-router";
import type { Card, MonthData } from "../../api";
import { CardPurchases } from "../../cards/CardPurchases";
import { CardStack } from "../../cards/CardStack";
import { CardState } from "../../cards/CardState";
import { viewsOf } from "../../cards/view";
import { currentMonth } from "../../format";
import { Scene } from "../../motion/Scene";
import { CardPurchasesPanel } from "../../panels/CardPurchasesPanel";
import type { PigbotHandle } from "../../pigbot/PigbotWindow";
import { pathOf, pathOfCard } from "../../routes";
import { usePhone } from "../../ui/phone";
import { Hero } from "./Hero";
import { KindBars } from "./KindBars";
import { QuickEntry } from "./QuickEntry";
import { SpendingCharts } from "./SpendingCharts";
import { shownSpending, SpendingSection } from "./SpendingSection";

interface Props {
  month: string;
  data: MonthData;
  /** The month of today, to which a quick entry goes. */
  now: MonthData;
  cards: Card[];
}

export function HomePage({ month, data, now, cards }: Props) {
  const pig = useRef<PigbotHandle>(null);
  const [chosen, setChosen] = useState("Mercado");
  const [opened, setOpened] = useState<{ id: string; origin: HTMLElement } | null>(null);
  const phone = usePhone();
  // On the computer there is room to say when the credit of the voucher comes.
  const views = viewsOf(cards, month, data).map((view) =>
    view.voucher && !phone ? { ...view, short: view.text } : view,
  );
  const openedView = views.find((view) => view.id === opened?.id);
  const rows = shownSpending(data.spending);
  const categories = {
    rows,
    spent: data.money.spent,
    chosen: rows.some((row) => row.category === chosen) ? chosen : "Mercado",
    onChoose: setChosen,
  };

  const deck = views.length > 0 && (
    <Scene name="home/cards" className="section home-cards">
      <header className="arrive">
        <h2>Nossos cartões</h2>
        <Link className="text-button" to={pathOf(month, "cartoes")}>
          Ver faturas
        </Link>
      </header>
      <CardStack
        key={month === currentMonth() ? "now" : month}
        className="card-stack home-deck"
        cards={views}
        shown={phone ? undefined : 27.03}
        onOpenFront={phone ? undefined : (card, origin) => setOpened({ id: card.id, origin })}
      >
        {(front) =>
          phone && (
            <>
              <CardState card={front} className="changed" />
              <CardPurchases
                card={front}
                data={data}
                month={month}
                limit={4}
                path={pathOfCard(month, front.id)}
              />
            </>
          )
        }
      </CardStack>
    </Scene>
  );

  return (
    <div className="page home-page">
      <QuickEntry today={now.today} cards={cards} vale={now.vale} onSaved={setChosen} />
      <Hero data={data} month={month} pig={pig} />
      <div className="home-columns">
        {phone ? (
          <>
            {deck}
            <KindBars kinds={data.kinds} spent={data.money.spent} />
            <SpendingSection month={month} {...categories} />
          </>
        ) : (
          <>
            <SpendingCharts month={month} kinds={data.kinds} {...categories} />
            {deck}
          </>
        )}
      </div>
      {opened && openedView && (
        <CardPurchasesPanel
          card={openedView}
          origin={opened.origin}
          data={data}
          month={month}
          path={pathOfCard(month, openedView.id)}
          onClose={() => setOpened(null)}
        />
      )}
    </div>
  );
}
