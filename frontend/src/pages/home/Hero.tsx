import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { MonthData } from "../../api";
import { addMonths, daysBetween, formatReais, nameOfMonth } from "../../format";
import { addMoney, compareMoney, negate } from "../../money-input";
import { motionAllowed } from "../../motion";
import { animate, easeInOut } from "../../motion/animate";
import { Scene, useArrived } from "../../motion/Scene";
import { useOpenPanel } from "../../panels/PanelHost";
import { PigbotWindow, type PigbotHandle } from "../../pigbot/PigbotWindow";
import { pathOf } from "../../routes";
import { plural } from "../../text";
import { MonthBar } from "../../ui/MonthBar";
import { MoneyText } from "../../ui/MoneyText";

interface Props {
  data: MonthData;
  month: string;
  pig: React.RefObject<PigbotHandle | null>;
}

interface Shown {
  have: number;
  saved: number;
  spent: number;
  /** All the money of the month, which fills the bar. */
  base: number;
}

function amountsOf({ money }: MonthData): Shown {
  const [have, saved, spent] = [money.balance, money.saved, money.spent].map(Number) as [
    number,
    number,
    number,
  ];
  return { have, saved, spent, base: have + saved + spent };
}

/** The numbers and the bar always move together, so one animation paints them all. */
function useMoney(data: MonthData, month: string, onOpened: () => void) {
  const root = useRef<HTMLDivElement>(null);
  const shown = useRef<Shown>(amountsOf(data));
  const arrived = useArrived();
  const [opening, setOpening] = useState(() => !arrived && motionAllowed());
  const target = amountsOf(data);
  const key = [month, target.have, target.saved, target.spent].join("/");

  function paint(now: Shown) {
    shown.current = now;
    for (const element of root.current!.querySelectorAll<HTMLElement>("[data-show]")) {
      const value = now[element.dataset.show as keyof Shown];
      element.textContent = formatReais(value.toFixed(2));
    }
    const part = (value: number) => (now.base > 0 ? Math.min(1, Math.max(0, value) / now.base) : 0);
    const { style } = root.current!;
    style.setProperty("--have", String(part(now.have)));
    style.setProperty("--saved", String(part(Math.max(0, now.have) + now.saved)));
  }

  function go(to: Shown, ms: number, options: Parameters<typeof animate>[2] = {}) {
    const from = { ...shown.current };
    const between = (name: keyof Shown, x: number) => from[name] + (to[name] - from[name]) * x;
    return animate(
      ms,
      (x) =>
        paint(
          x === 1
            ? to
            : {
                have: between("have", x),
                saved: between("saved", x),
                spent: between("spent", x),
                base: between("base", x),
              },
        ),
      options,
    );
  }

  useLayoutEffect(() => {
    if (!opening) return go(target, 900);
    const { saved, base } = target;
    paint({ have: base, saved: 0, spent: 0, base });
    if (!arrived) return;
    // First what was saved, and then one category at a time.
    const steps = Object.values(data.money.by_category)
      .map(Number)
      .filter((amount) => amount > 0);
    let stop = go({ have: base - saved, saved, spent: 0, base }, 420, {
      delay: 850,
      onEnd: next,
    });
    function next() {
      const amount = steps.shift();
      if (amount === undefined) {
        paint(target);
        setOpening(false);
        onOpened();
        return;
      }
      const { have, spent } = shown.current;
      stop = go({ have: have - amount, saved, spent: spent + amount, base }, 430, {
        ease: easeInOut,
        onEnd: next,
      });
    }
    return () => stop();
  }, [key, arrived, opening]);

  return root;
}

export function Hero(props: Props) {
  return (
    <Scene name="home/hero" className="band hero">
      <HeroContent {...props} />
    </Scene>
  );
}

function HeroContent({ data, month, pig }: Props) {
  const { money } = data;
  const [open, setOpen] = useState(false);
  const root = useMoney(data, month, () => pig.current?.play("wave"));

  // Pigbot reacts to what changes in the month on screen, and not to another month.
  const before = useRef({ month, balance: money.balance });
  useEffect(() => {
    const { month: last, balance } = before.current;
    before.current = { month, balance: money.balance };
    if (last !== month) return;
    const change = compareMoney(money.balance, balance);
    if (change) pig.current?.play(change < 0 ? "lose" : "celebrate");
  }, [month, money.balance, pig]);

  const long = [money.balance, money.spent].some((value) => Math.abs(Number(value)) >= 100_000);
  const sum = [
    [`Sobra de ${nameOfMonth(addMonths(month, -1))}`, money.carried],
    ["Salário", money.salary],
    ["Dinheiro extra", money.extra],
    ["Guardamos em metas", negate(money.saved)],
    ["Já gastamos", negate(money.spent)],
  ] as const;

  return (
    <div ref={root} className={long ? "contents long-money" : "contents"}>
      <MonthBar month={month} pathIn={(other) => pathOf(other, "")} />
      <div className="have arrive i1">
        <h1>{money.forecast ? "Previsão do que vamos ter" : "Dinheiro que temos"}</h1>
        <Amount name="have" value={money.balance} className="have-number" />
      </div>
      <div className="spent arrive i2">
        <h2>{money.forecast ? "Já comprometido" : "Já gastamos"}</h2>
        <Amount name="spent" value={money.spent} />
      </div>
      <div className="saved arrive i2">
        <h2>Guardamos em metas</h2>
        <Amount name="saved" value={money.saved} />
      </div>
      <div className="window-place arrive i1">
        <PigbotWindow ref={pig} mood={money.mood} />
      </div>
      <div className="money-bar arrive i3" aria-hidden="true">
        <div className="money-tube">
          <i className="tube-have" />
          <i className="tube-saved" />
        </div>
      </div>
      <div className="legend-line">
        <ul className="money-legend arrive i4">
          <li>
            <i style={{ background: "var(--temos)" }} />
            Temos <Amount name="have" value={money.balance} bold />
          </li>
          <li>
            <i style={{ background: "var(--guardado)" }} />
            Guardamos em metas <Amount name="saved" value={money.saved} bold />
          </li>
          <li>
            <i style={{ background: "var(--gasto)" }} />
            {money.forecast ? "Comprometido" : "Já gastamos"}{" "}
            <Amount name="spent" value={money.spent} bold />
          </li>
        </ul>
        <button
          type="button"
          className="text-button see-sum arrive i5"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {open ? "Fechar a conta" : "Ver a conta completa"}
        </button>
      </div>
      <Salaries data={data} month={month} />
      <div className={open ? "fold open" : "fold"} inert={!open}>
        <div>
          <dl className="sum-lines">
            {sum.map(([name, amount]) => (
              <div key={name} className="contents">
                <dt>{name}</dt>
                <dd>
                  <MoneyText value={amount} />
                </dd>
              </div>
            ))}
            <dt className="total">{money.forecast ? "Previsão" : "Dinheiro que temos"}</dt>
            <dd className="total">
              <MoneyText value={money.balance} />
            </dd>
          </dl>
        </div>
      </div>
    </div>
  );
}

interface AmountProps {
  name: keyof Shown;
  value: string;
  className?: string;
  bold?: boolean;
}

/** An amount that the animation of the money paints. */
function Amount({ name, value, className, bold }: AmountProps) {
  const Tag = bold ? "b" : "p";
  return (
    <Tag className={className}>
      <span data-show={name} aria-hidden="true">
        {formatReais(value)}
      </span>
      <MoneyText className="visually-hidden" value={value} cents />
    </Tag>
  );
}

function Salaries({ data, month }: { data: MonthData; month: string }) {
  const openPanel = useOpenPanel();
  const { today, money, salaries, bills } = data;
  const current = today.slice(0, 7);
  const unpaid = bills.filter((bill) => !bill.paid).length;
  const day = (date: string) => `dia ${Number(date.slice(8))}`;

  return (
    <div className="salaries arrive i5">
      {month < current && (
        <p>
          <span className="pill pill-received">Mês fechado</span>
          {compareMoney(money.balance, "0.00") >= 0
            ? `Sobraram ${formatReais(money.balance)}, que passaram para ${nameOfMonth(addMonths(month, 1))}`
            : `Faltaram ${formatReais(negate(money.balance))}, que saíram de ${nameOfMonth(addMonths(month, 1))}`}
        </p>
      )}
      {month > current && (
        <p>
          <span className="pill pill-coming">Previsão</span>
          <span className="support">
            Já conta com {formatReais(addMoney(money.salary, money.extra))} que ainda vão entrar
          </span>
        </p>
      )}
      {month === current &&
        salaries.map((salary) => (
          <p key={salary.entry_id}>
            {salary.received ? (
              <>
                <span className="pill pill-received">Caiu</span>
                {salary.description}, {day(salary.due_date)}, {formatReais(salary.amount)}
              </>
            ) : (
              <>
                <span className="pill pill-coming">
                  {daysBetween(today, salary.due_date) === 1
                    ? "Cai amanhã"
                    : `Cai em ${plural(daysBetween(today, salary.due_date), "dia", "dias")}`}
                </span>
                <span className="support">
                  {salary.description}, <span className="wide">{day(salary.due_date)}, </span>
                  ainda fora da conta
                </span>
              </>
            )}
          </p>
        ))}
      {bills.length > 0 && (
        <p>
          <button
            type="button"
            className="text-button"
            onClick={() => openPanel({ panel: "bills", month })}
          >
            {unpaid ? plural(unpaid, "conta a pagar", "contas a pagar") : "Todas as contas pagas"}
          </button>
        </p>
      )}
    </div>
  );
}
