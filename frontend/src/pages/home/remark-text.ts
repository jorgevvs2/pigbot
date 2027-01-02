import type { Remark } from "../../api";
import type { NoticeText } from "../../panels/notice-text";
import type { IconName } from "../../ui/icons";
import { formatReais, nameOfMonth } from "../../format";

/** For the ones that do not show the icon of their category. */
export const REMARK_ICONS: Partial<Record<Remark["kind"], IconName>> = {
  per_day: "dia",
  out_of_money: "dia",
  less_than_before: "desce",
  more_than_before: "sobe",
  month_closed: "cofre",
};

const lastDay = (month: string) =>
  new Date(Number(month.slice(0, 4)), Number(month.slice(5, 7)), 0).getDate();

export function remarkText(remark: Remark, month: string, today: string): string {
  const { kind, category } = remark;
  const amount = formatReais((remark.amount ?? "0.00").replace("-", ""));
  const other = remark.month ? nameOfMonth(remark.month) : "";
  const current = month === today.slice(0, 7);
  const withCategory = category ? ` com ${category.toLowerCase()}` : "";
  switch (kind) {
    case "over_limit":
      return `${category} passou ${amount} do limite. ${
        current ? `Vamos segurar até o dia ${lastDay(month)}?` : "Vale rever esse limite."
      }`;
    case "near_limit":
      return `${category} está quase no limite. Ainda cabem ${amount}.`;
    case "per_day":
      return `Até o fim do mês, dá para gastar ${amount} por dia.`;
    case "out_of_money":
      return "O dinheiro do mês acabou. Melhor esperar o próximo salário.";
    case "less_than_before":
      return `Gastamos ${amount} a menos${withCategory} do que em ${other}.`;
    case "more_than_before":
      return current && category
        ? `Este mês gastamos mais${withCategory}: ${amount} acima de ${other}.`
        : `Gastamos ${amount} a mais${withCategory} do que em ${other}.`;
    case "month_closed":
      return remark.amount?.startsWith("-")
        ? `O mês fechou devendo ${amount} para ${other}.`
        : `O mês fechou com ${amount}, que passaram para ${other}.`;
  }
}

/** The same, for the list of notices of the current month. */
export function remarkNotice(remark: Remark, today: string): NoticeText {
  const { kind, category } = remark;
  const amount = formatReais((remark.amount ?? "0.00").replace("-", ""));
  const other = remark.month ? nameOfMonth(remark.month) : "";
  const withCategory = category ? ` com ${category.toLowerCase()}` : "";
  switch (kind) {
    case "over_limit":
      return {
        title: `${category} passou ${amount} do limite`,
        detail: `Vamos segurar até o dia ${lastDay(today.slice(0, 7))}?`,
      };
    case "near_limit":
      return { title: `${category} está quase no limite`, detail: `Ainda cabem ${amount}` };
    case "per_day":
      return { title: `Dá para gastar ${amount} por dia`, detail: "Até o fim do mês" };
    case "out_of_money":
      return {
        title: "O dinheiro do mês acabou",
        detail: "Melhor esperar o próximo salário",
      };
    case "less_than_before":
      return {
        title: `Gastamos ${amount} a menos${withCategory}`,
        detail: `Comparado com ${other}`,
      };
    case "more_than_before":
      return {
        title: `Gastamos ${amount} a mais${withCategory}`,
        detail: `Comparado com ${other}`,
      };
    case "month_closed":
      return remark.amount?.startsWith("-")
        ? { title: `O mês fechou devendo ${amount}`, detail: `Passaram para ${other}` }
        : { title: `O mês fechou com ${amount}`, detail: `Passaram para ${other}` };
  }
}
