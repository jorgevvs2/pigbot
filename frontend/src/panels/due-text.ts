import type { Bill, Invoice } from "../api";
import { daysBetween, nameOfMonth } from "../format";
import { plural } from "../text";

const NO_DATES = "Informe o fechamento e o vencimento";

/** "dia 22", with the month when it is not the one of today. */
export function dayOf(date: string, today: string): string {
  const month = date.slice(0, 7);
  return `dia ${Number(date.slice(8))}${month === today.slice(0, 7) ? "" : ` de ${nameOfMonth(month)}`}`;
}

/** "em 4 dias", "amanhã" or "hoje". */
export function until(date: string, today: string): string {
  const days = daysBetween(today, date);
  return days === 0 ? "hoje" : days === 1 ? "amanhã" : `em ${days} dias`;
}

const ahead = (verb: string, date: string, today: string) =>
  date === today ? `${verb} hoje` : `${verb} ${until(date, today)}, ${dayOf(date, today)}`;

function paidText(date: string | null, today: string): string {
  if (date === null) return "Paga";
  return date === today ? `Paga hoje, ${dayOf(date, today)}` : `Paga no ${dayOf(date, today)}`;
}

export function dueText(bill: Bill, today: string): string {
  if (bill.paid) return paidText(bill.paid_on, today);
  if (bill.due_on === null) return NO_DATES;
  return bill.due_on < today
    ? `Venceu ${dayOf(bill.due_on, today)}`
    : ahead("Vence", bill.due_on, today);
}

const agoText = (date: string, today: string) =>
  `Venceu há ${plural(daysBetween(date, today), "dia", "dias")}`;

/** What comes after the status: "Fecha em 5 dias, dia 23". */
export function invoiceText(invoice: Invoice, today: string): string {
  const { status, closes_on, due_on, paid_on } = invoice;
  if (status === "paid") return paidText(paid_on, today);
  if (status === "open" && closes_on) return ahead("Fecha", closes_on, today);
  if (!status || !due_on) return NO_DATES;
  if (due_on >= today) return ahead("Vence", due_on, today);
  // A closed invoice past its day has nothing to pay, so nobody is late.
  return status === "late"
    ? `${agoText(due_on, today)}, ${dayOf(due_on, today)}`
    : `Venceu ${dayOf(due_on, today)}`;
}

/** Status and text in few words, for the cards that are behind another one. */
export function invoiceShort(invoice: Invoice, today: string): string {
  if (!invoice.status) return "Sem datas";
  const text = invoiceText(invoice, today);
  const first = text.split(",")[0]!;
  if (invoice.status === "paid") return first;
  const label = { open: "Aberta", closed: "Fechada", late: "Atrasada" }[invoice.status];
  return `${label}, ${first[0]!.toLowerCase()}${first.slice(1)}`;
}
