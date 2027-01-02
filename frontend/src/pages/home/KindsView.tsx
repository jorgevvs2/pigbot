import { useState, type CSSProperties } from "react";
import type { KindTotal } from "../../api";
import { Icon } from "../../ui/Icon";
import type { IconName } from "../../ui/icons";
import { MoneyText } from "../../ui/MoneyText";
import { Donut } from "./Donut";
import { KIND_NAMES, kindDetail, shareOf } from "./kind-text";

const ICONS: Record<KindTotal["kind"], IconName> = {
  fixed: "cal",
  installment: "parcelados",
  single: "compras",
};

interface Props {
  kinds: KindTotal[];
  spent: string;
  active: boolean;
}

/** The spending of the month by kind: the chart and its list. */
export function KindsView({ kinds, spent, active }: Props) {
  const [chosen, setChosen] = useState<KindTotal["kind"]>("installment");
  const current = kinds.find(({ kind }) => kind === chosen);
  return (
    <div className="spending">
      <div className="donut">
        <Donut
          slices={kinds.map(({ kind, total }, i) => ({
            id: kind,
            value: Number(total),
            color: `var(--ti${i})`,
          }))}
          chosen={chosen}
          active={active}
        />
        <div key={chosen} className="donut-center changed2">
          <b>{KIND_NAMES[chosen]}</b>
          <strong>{shareOf(current?.total ?? "0.00", spent)}%</strong>
          <small>dos gastos</small>
        </div>
      </div>
      <div className="kind-list">
        {kinds.map((item, i) => {
          const share = shareOf(item.total, spent);
          return (
            <button
              key={item.kind}
              type="button"
              className={item.kind === chosen ? "kind-row chosen" : "kind-row"}
              style={{ "--k": `var(--ti${i})`, "--p": share } as CSSProperties}
              aria-pressed={item.kind === chosen}
              onClick={() => setChosen(item.kind)}
              onPointerEnter={(event) => event.pointerType === "mouse" && setChosen(item.kind)}
              onFocus={(event) =>
                event.currentTarget.matches(":focus-visible") && setChosen(item.kind)
              }
            >
              <span className="category-icon">
                <Icon name={ICONS[item.kind]} />
              </span>
              <b>{KIND_NAMES[item.kind]}</b>
              <strong>
                <MoneyText value={item.total} run={700} />
              </strong>
              <small>{kindDetail(item)}</small>
              <small>{share}% do total</small>
              <span className="meter">
                <i />
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
