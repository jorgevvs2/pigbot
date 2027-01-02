import type { KindTotal } from "../../api";
import { plural } from "../../text";

export const KIND_NAMES: Record<KindTotal["kind"], string> = {
  fixed: "Fixos",
  installment: "Parcelados",
  single: "Gastos únicos",
};

/** What is in the total: names of fixed expenses, or how many purchases. */
export function kindDetail({ kind, count, examples }: KindTotal): string {
  if (count === 0) return "Nada neste mês";
  if (kind === "installment") return plural(count, "parcela", "parcelas");
  if (kind === "single") return `${plural(count, "compra", "compras")} no mês`;
  const names = examples.join(", ").toLowerCase();
  return names.charAt(0).toUpperCase() + names.slice(1);
}

/** In percent of everything that was spent. */
export const shareOf = (part: string, all: string): number =>
  Number(all) > 0 ? Math.round((Number(part) / Number(all)) * 100) : 0;
