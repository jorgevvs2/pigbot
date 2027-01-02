import { expect, test } from "vitest";
import type { KindTotal } from "../../api";
import { kindDetail, shareOf } from "./kind-text";

test.each<[Partial<KindTotal>, string]>([
  [{ kind: "fixed", count: 2, examples: ["Aluguel", "Internet"] }, "Aluguel, internet"],
  [{ kind: "installment", count: 1 }, "1 parcela"],
  [{ kind: "installment", count: 4 }, "4 parcelas"],
  [{ kind: "single", count: 23 }, "23 compras no mês"],
  [{ kind: "fixed", count: 0, examples: [] }, "Nada neste mês"],
])("%o says %s", (part, text) => expect(kindDetail(part as KindTotal)).toBe(text));

test("a month without expenses has no shares", () => {
  expect(shareOf("520.00", "2860.00")).toBe(18);
  expect(shareOf("0.00", "0.00")).toBe(0);
  expect(shareOf("0.00", "-5.00")).toBe(0);
});
