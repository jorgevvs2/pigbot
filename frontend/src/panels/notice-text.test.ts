import { expect, test } from "vitest";
import type { Bill, NoticeChange } from "../api";
import { changeText, pendingText } from "./notice-text";

const TODAY = "2026-10-18";
const R = "R$\u00a0";
const bill = (part: Partial<Bill>) =>
  ({
    kind: "fixed",
    name: "Energia",
    month: "2026-10",
    amount: "170.00",
    late: false,
    ...part,
  }) as Bill;
const invoice = (part: Partial<Bill>) =>
  bill({ kind: "invoice", name: "Mercado Pago", amount: "380.00", ...part });

test.each<[Bill, string, string]>([
  [bill({ late: true, due_on: "2026-10-16" }), "Energia venceu no dia 16", `Faltam ${R}170`],
  [
    bill({ late: true, due_on: "2026-09-16" }),
    "Energia venceu no dia 16 de setembro",
    `Faltam ${R}170`,
  ],
  [bill({ due_on: TODAY }), "Energia vence hoje", `${R}170`],
  [bill({ due_on: "2026-10-19" }), "Energia vence amanhã", `${R}170, no dia 19`],
  [invoice({ due_on: "2026-10-22" }), "Mercado Pago vence em 4 dias", `${R}380, no dia 22`],
  [
    invoice({ late: true, due_on: "2026-10-15" }),
    "A fatura do Mercado Pago venceu",
    `${R}380, no dia 15`,
  ],
  [
    invoice({ late: true, due_on: null, month: "2026-09" }),
    "A fatura do Mercado Pago ainda não foi paga",
    `${R}380, de setembro`,
  ],
])("the pending %o", (one, title, detail) =>
  expect(pendingText(one, TODAY)).toEqual({ title, detail }),
);

const change = (part: Partial<NoticeChange>): NoticeChange => ({
  kind: "saved",
  name: "Viagem de férias",
  amount: "200.00",
  date: "2026-10-10",
  saved_from: null,
  ...part,
});

test.each<[NoticeChange, string, string]>([
  [
    change({ kind: "invoice_paid", name: "Nubank", amount: "520.00", date: "2026-10-14" }),
    "A fatura do Nubank foi paga",
    `${R}520, no dia 14`,
  ],
  [
    change({ saved_from: "Conta do Itaú" }),
    `Guardamos ${R}200 em Viagem de férias`,
    "Saiu da conta do Itaú, no dia 10",
  ],
  [
    change({ name: null, saved_from: "Dinheiro acumulado", date: TODAY }),
    `Guardamos ${R}200 sem meta`,
    "Saiu do dinheiro acumulado, hoje",
  ],
  [change({}), `Guardamos ${R}200 em Viagem de férias`, "No dia 10"],
  [
    change({ kind: "salary_received", name: "Salário do Caio", date: "2026-10-05" }),
    "O salário do Caio caiu",
    `${R}200, no dia 5`,
  ],
  [change({ kind: "salary_received", name: "Bolsa" }), "Bolsa caiu", `${R}200, no dia 10`],
])("the change %o", (one, title, detail) =>
  expect(changeText(one, TODAY)).toEqual({ title, detail }),
);
