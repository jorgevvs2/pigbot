import type { Bill, NoticeChange } from "../api";
import { formatReais, nameOfMonth } from "../format";
import { dayOf, until } from "./due-text";

export interface NoticeText {
  title: string;
  detail: string;
}

const ACCUMULATED = "Dinheiro acumulado";

const onDay = (date: string, today: string) =>
  date === today ? "hoje" : `no ${dayOf(date, today)}`;

const withCapital = (text: string) => text[0]!.toUpperCase() + text.slice(1);

/** A bill that is late or due in a few days. */
export function pendingText(bill: Bill, today: string): NoticeText {
  const { kind, name, due_on, late } = bill;
  const amount = formatReais(bill.amount);
  if (due_on === null) {
    return {
      title: `A fatura do ${name} ainda não foi paga`,
      detail: `${amount}, de ${nameOfMonth(bill.month)}`,
    };
  }
  if (late) {
    return kind === "invoice"
      ? { title: `A fatura do ${name} venceu`, detail: `${amount}, no ${dayOf(due_on, today)}` }
      : { title: `${name} venceu no ${dayOf(due_on, today)}`, detail: `Faltam ${amount}` };
  }
  return {
    title: `${name} vence ${until(due_on, today)}`,
    detail: due_on === today ? amount : `${amount}, no ${dayOf(due_on, today)}`,
  };
}

/** "Conta do Itaú" is how the site stores where the money came from. */
function originText(savedFrom: string | null): string {
  if (savedFrom === ACCUMULATED) return "Saiu do dinheiro acumulado, ";
  return savedFrom?.startsWith("Conta ") ? `Saiu da c${savedFrom.slice(1)}, ` : "";
}

export function changeText(change: NoticeChange, today: string): NoticeText {
  const amount = formatReais(change.amount);
  const day = onDay(change.date, today);
  switch (change.kind) {
    case "invoice_paid":
      return { title: `A fatura do ${change.name} foi paga`, detail: `${amount}, ${day}` };
    case "saved":
      return {
        title: `Guardamos ${amount} ${change.name === null ? "sem meta" : `em ${change.name}`}`,
        detail: withCapital(originText(change.saved_from) + day),
      };
    case "salary_received": {
      const name = (change.name ?? "Salário").replace(/^Salário(?= |$)/, "O salário");
      return { title: `${name} caiu`, detail: `${amount}, ${day}` };
    }
  }
}
