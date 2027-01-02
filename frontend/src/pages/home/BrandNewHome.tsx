import { useState } from "react";
import type { MonthData } from "../../api";
import { CardPanel } from "../../panels/CardPanel";
import { useOpenPanel } from "../../panels/PanelHost";
import { EmptyPage } from "../../ui/EmptyState";
import { Icon } from "../../ui/Icon";

/** The first visit, with the three steps that make the numbers mean something. */
export function BrandNewHome({ month, data }: { month: string; data: MonthData }) {
  const openPanel = useOpenPanel();
  const [addingCard, setAddingCard] = useState(false);
  const steps = [
    {
      icon: "dinheiro",
      title: "Conte quanto entrou",
      text: "O salário do mês e o que sobrou do anterior.",
      action: "Adicionar salário",
      open: () => openPanel({ panel: "salary", month }),
    },
    {
      icon: "cartoes",
      title: "Adicione os cartões",
      text: "Com o dia em que a fatura fecha e o dia em que vence.",
      action: "Adicionar cartão",
      open: () => setAddingCard(true),
    },
    {
      icon: "mercado",
      title: "Lance o primeiro gasto",
      text: "Aqui no site ou com a foto do comprovante no Telegram.",
      action: "Novo lançamento",
      open: () => openPanel({ panel: "entry", month }),
    },
  ] as const;
  return (
    <div className="page empty-page">
      <EmptyPage
        mood="calm"
        title="Vamos começar?"
        text="O Pigbot ainda não tem nada para mostrar. Com estes três passos, ele já diz quanto dinheiro temos."
      />
      <section className="section first-steps" aria-label="Primeiros passos">
        {steps.map(({ icon, title, text, action, open }) => (
          <div key={icon} className="first-step">
            <span className="category-icon">
              <Icon name={icon} />
            </span>
            <b>{title}</b>
            <p>{text}</p>
            <button type="button" className="text-button" onClick={open}>
              {action}
            </button>
          </div>
        ))}
      </section>
      {addingCard && <CardPanel month={month} data={data} onClose={() => setAddingCard(false)} />}
    </div>
  );
}
