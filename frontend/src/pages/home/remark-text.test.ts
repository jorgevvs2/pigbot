import { expect, test } from "vitest";
import type { Remark } from "../../api";
import { remarkNotice, remarkText } from "./remark-text";

const remark = (kind: Remark["kind"], rest: Partial<Remark> = {}): Remark => ({
  kind,
  category: null,
  amount: null,
  month: null,
  ...rest,
});
const R = "R$\u00a0";

test.each<[Remark, string, string]>([
  [
    remark("over_limit", { category: "Lazer", amount: "10.00" }),
    "2026-10",
    `Lazer passou ${R}10 do limite. Vamos segurar até o dia 31?`,
  ],
  [
    remark("over_limit", { category: "Lazer", amount: "10.00" }),
    "2026-09",
    `Lazer passou ${R}10 do limite. Vale rever esse limite.`,
  ],
  [
    remark("near_limit", { category: "Casa", amount: "30.00" }),
    "2026-10",
    `Casa está quase no limite. Ainda cabem ${R}30.`,
  ],
  [
    remark("per_day", { amount: "112.00" }),
    "2026-10",
    `Até o fim do mês, dá para gastar ${R}112 por dia.`,
  ],
  [
    remark("out_of_money"),
    "2026-10",
    "O dinheiro do mês acabou. Melhor esperar o próximo salário.",
  ],
  [
    remark("less_than_before", { category: "Mercado", amount: "70.00", month: "2026-09" }),
    "2026-10",
    `Gastamos ${R}70 a menos com mercado do que em setembro.`,
  ],
  [
    remark("more_than_before", { category: "Lazer", amount: "40.00", month: "2026-09" }),
    "2026-10",
    `Este mês gastamos mais com lazer: ${R}40 acima de setembro.`,
  ],
  [
    remark("more_than_before", { category: "Lazer", amount: "40.00", month: "2026-08" }),
    "2026-09",
    `Gastamos ${R}40 a mais com lazer do que em agosto.`,
  ],
  [
    remark("less_than_before", { amount: "90.00", month: "2026-08" }),
    "2026-09",
    `Gastamos ${R}90 a menos do que em agosto.`,
  ],
  [
    remark("more_than_before", { amount: "90.00", month: "2026-08" }),
    "2026-09",
    `Gastamos ${R}90 a mais do que em agosto.`,
  ],
  [
    remark("month_closed", { amount: "420.00", month: "2026-10" }),
    "2026-09",
    `O mês fechou com ${R}420, que passaram para outubro.`,
  ],
  [
    remark("month_closed", { amount: "-20.00", month: "2026-10" }),
    "2026-09",
    `O mês fechou devendo ${R}20 para outubro.`,
  ],
])("%o in %s says %s", (one, month, text) =>
  expect(remarkText(one, month, "2026-10-18")).toBe(text),
);

test.each<[Remark, string, string]>([
  [
    remark("over_limit", { category: "Lazer", amount: "10.00" }),
    `Lazer passou ${R}10 do limite`,
    "Vamos segurar até o dia 31?",
  ],
  [
    remark("near_limit", { category: "Casa", amount: "30.00" }),
    "Casa está quase no limite",
    `Ainda cabem ${R}30`,
  ],
  [remark("per_day", { amount: "112.00" }), `Dá para gastar ${R}112 por dia`, "Até o fim do mês"],
  [remark("out_of_money"), "O dinheiro do mês acabou", "Melhor esperar o próximo salário"],
  [
    remark("less_than_before", { category: "Mercado", amount: "70.00", month: "2026-09" }),
    `Gastamos ${R}70 a menos com mercado`,
    "Comparado com setembro",
  ],
  [
    remark("more_than_before", { category: "Lazer", amount: "40.00", month: "2026-09" }),
    `Gastamos ${R}40 a mais com lazer`,
    "Comparado com setembro",
  ],
])("%o as a notice", (one, title, detail) =>
  expect(remarkNotice(one, "2026-10-18")).toEqual({ title, detail }),
);
