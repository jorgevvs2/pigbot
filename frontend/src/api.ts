import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { showToast } from "./ui/Toast";
import { DEMO, demoFetch } from "./demo";
import { today } from "./format";
import type { Mood } from "./pigbot/moods";

export type Kind =
  | "single"
  | "installment"
  | "fixed"
  | "income"
  | "fixed_income"
  | "contribution"
  | "opening_balance"
  | "investment"
  | "redemption"
  | "yield";

const among = (kinds: Kind[]) => (kind: Kind) => kinds.includes(kind);
export const isExpense = among(["single", "installment", "fixed"]);
export const isIncome = among(["income", "fixed_income"]);
export const isSaving = among(["contribution", "opening_balance"]);

export interface User {
  username: string;
  display_name: string;
}

export interface EntryData {
  kind: Kind;
  description: string;
  category: string;
  payment_method: string | null;
  amount: string;
  start_month: string;
  day: number;
  total_months: number | null;
  paid_before: number;
  person: string | null;
  /** When it happened, if it is known and not the due date. */
  occurred_on: string | null;
  /** Only of what was saved: where the money came from. */
  saved_from: string | null;
}

export interface Entry extends EntryData {
  id: string;
  last_month: string | null;
  settled_count: number;
}

export interface Occurrence {
  entry_id: string;
  kind: Kind;
  description: string;
  category: string;
  payment_method: string | null;
  amount: string;
  due_date: string;
  /** Null for a card purchase of which only the invoice is known. */
  occurred_on: string | null;
  installment: number | null;
  total_months: number | null;
  person: string | null;
  settled: boolean;
  reimbursed: boolean;
  created_at: string;
}

export interface VoucherConfig {
  start_month: string;
  opening_balance: string;
  monthly_credit: string;
  credit_day: number;
}

export type CardColor = "orange" | "blue" | "yellow" | "purple" | "green";

export interface Card {
  /** How the entries and the address call it. Does not change with the name. */
  payment_method: string;
  name: string;
  bank: string;
  color: CardColor;
  closing_day: number | null;
  due_day: number | null;
  inactive_since: string | null;
}

/** The money we have in the month. */
export interface Money {
  month: string;
  carried: string;
  salary: string;
  salary_pending: string;
  extra: string;
  saved: string;
  fixed: string;
  installments: string;
  single: string;
  by_category: Record<string, string>;
  /** A future month, in which every income already counts. */
  forecast: boolean;
  received: string;
  spent: string;
  balance: string;
  mood: Mood;
}

export interface Salary {
  entry_id: string;
  description: string;
  amount: string;
  due_date: string;
  received: boolean;
}

/** An entry in the month in which it counts, which may be before its invoice. */
export interface Movement extends Occurrence {
  /** The month to use in /settlements and /reimbursements. */
  settle_month: string;
  /** Null for a card purchase of which only the invoice is known. */
  charged_on: string | null;
}

export interface Spending {
  category: string;
  spent: string;
  limit: string | null;
  /** Negative when it went over the limit. */
  remaining: string | null;
}

export interface KindTotal {
  kind: "fixed" | "installment" | "single";
  total: string;
  count: number;
  examples: string[];
}

export interface Invoice {
  card: string;
  /** The one in which it is due. */
  month: string;
  /** Null when it is not paid and the card has no dates. */
  status: "open" | "closed" | "paid" | "late" | null;
  closes_on: string | null;
  due_on: string | null;
  /** Null also when it was paid on an unknown day. */
  paid_on: string | null;
  progress: number | null;
  total: string;
  ours: string;
  others: string;
  entries: Movement[];
}

export interface VoucherMonth {
  carried: string;
  credit: string;
  credit_received: boolean;
  credit_day: number;
  spent: string;
  balance: string;
}

export interface MonthAmount {
  month: string;
  amount: string;
}

export interface Receivable {
  entry_id: string;
  settle_month: string;
  person: string;
  description: string;
  payment_method: string;
  amount: string;
  received: boolean;
  received_on: string | null;
}

export interface Bill {
  key: string;
  kind: "fixed" | "invoice";
  entry_id: string | null;
  /** The one in which it is confirmed. It may be before the month on screen. */
  month: string;
  name: string;
  category: string | null;
  card: string | null;
  due_on: string | null;
  paid: boolean;
  paid_on: string | null;
  amount: string;
  late: boolean;
}

export interface Remark {
  kind:
    | "over_limit"
    | "near_limit"
    | "per_day"
    | "out_of_money"
    | "less_than_before"
    | "more_than_before"
    | "month_closed";
  category: string | null;
  amount: string | null;
  month: string | null;
}

export interface MonthData {
  today: string;
  money: Money;
  salaries: Salary[];
  movements: Movement[];
  spending: Spending[];
  kinds: KindTotal[];
  invoices: Invoice[];
  vale: VoucherMonth | null;
  upcoming_installments: MonthAmount[];
  receivables: Receivable[];
  bills: Bill[];
  remarks: Remark[];
}

/** What happened in the month of today. */
export interface NoticeChange {
  kind: "invoice_paid" | "saved" | "salary_received";
  /** Null when it was saved without a goal. */
  name: string | null;
  amount: string;
  date: string;
  saved_from: string | null;
}

/** Always about today, whatever month is on screen. */
export interface Notices {
  today: string;
  /** Late, or due in a few days. */
  pending: Bill[];
  remarks: Remark[];
  changes: NoticeChange[];
}

export interface Goal {
  category: string;
  name: string;
  target: string | null;
  initial: string;
  saved: string;
  monthly: string | null;
  remaining: string | null;
  percent: number | null;
  months_left: number | null;
}

export interface Saving {
  entry_id: string;
  date: string;
  /** Null when it was saved without a goal. */
  goal: string | null;
  saved_from: string | null;
  account: string | null;
  amount: string;
}

export interface YearAmounts {
  until_today: string;
  monthly: string;
  until_december: string;
}

export interface YearLine extends YearAmounts {
  name: string;
  icon: string;
  /** The voucher: on screen, but out of the sums. */
  separate: boolean;
  ended: boolean;
}

export interface YearGroup extends YearAmounts {
  key: string;
  lines: YearLine[];
}

export interface MonthMoney extends Money {
  state: string;
  free: string | null;
}

export interface YearOverview {
  year: number;
  today: string;
  carried: string;
  received: string;
  spent: string;
  fixed: string;
  installments: string;
  single: string;
  saved: string;
  balance: string;
  average: string;
  installments_average: string;
  most_expensive: MonthAmount | null;
  cheapest: MonthAmount | null;
  installment_share: number;
  receivable: string;
  groups: YearGroup[];
  months: MonthMoney[];
  categories: { category: string; total: string; percent: number; monthly: string }[];
  upcoming: { month: string; free: string; committed: string }[];
}

export interface Goals {
  goals: Goal[];
  without_goal: string;
  total: string;
  completed: number;
  accounts: { account: string | null; total: string }[];
  history: Saving[];
}

export interface Options {
  kinds: { value: Kind; label: string; categories: string[] }[];
  payment_methods: string[];
  people: string[];
  goal_names: Record<string, string>;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

function errorMessage(body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]?.type === "value_error") {
    return String(detail[0].msg).replace("Value error, ", "");
  }
  return Array.isArray(detail)
    ? "Confira os campos preenchidos."
    : "O servidor não respondeu como esperado. Tente de novo.";
}

/** Sends a JSON file as it is, or anything else as JSON. */
async function call(method: string, path: string, body?: unknown): Promise<Response> {
  let response: Response;
  try {
    response = DEMO
      ? await demoFetch(method, path)
      : await fetch(`/api/${path}`, {
          method,
          headers: body === undefined ? undefined : { "Content-Type": "application/json" },
          body: body === undefined || body instanceof Blob ? body : JSON.stringify(body),
        });
  } catch {
    throw new ApiError(0, "Sem conexão com o servidor.");
  }
  if (!response.ok) {
    throw new ApiError(response.status, errorMessage(await response.json().catch(() => null)));
  }
  return response;
}

export async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await call(method, path, body);
  return response.status === 204 ? (undefined as T) : response.json();
}

export const backupName = () => `PigBot_financas_backup_${today()}.json`;

export async function downloadBackup() {
  const content = await (await call("GET", "backup")).blob();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(content);
  link.download = backupName();
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}

export function useGet<T>(path: string, { cached = true } = {}) {
  return useQuery<T, ApiError>({
    queryKey: [path],
    queryFn: () => request<T>("GET", path),
    placeholderData: (previous) => previous,
    gcTime: cached ? undefined : 0,
  });
}

interface Change {
  method: "POST" | "PUT" | "DELETE";
  path: string;
  body?: unknown;
}

/** Any change can affect every total, so everything on screen is fetched again. */
export function useChange() {
  const client = useQueryClient();
  return useMutation<unknown, ApiError, Change>({
    mutationFn: ({ method, path, body }) => request(method, path, body),
    // In the demo every change is refused, and the message in the list may be off screen.
    onError: (error) => DEMO && showToast(error.message, "error"),
    // Not awaited: the caller must be able to close its form before the data reloads.
    onSettled: () => void client.invalidateQueries(),
  });
}
