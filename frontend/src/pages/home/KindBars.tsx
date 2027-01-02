import { useState, type CSSProperties } from "react";
import type { KindTotal } from "../../api";
import { Scene } from "../../motion/Scene";
import { MoneyText } from "../../ui/MoneyText";
import { KIND_NAMES, shareOf } from "./kind-text";

/** On the phone, under the cards. */
export function KindBars({ kinds, spent }: { kinds: KindTotal[]; spent: string }) {
  const [chosen, setChosen] = useState<number | null>(null);
  const long = kinds.some(({ total }) => Number(total) >= 100_000);
  return (
    <Scene name="home/kinds" className="section kinds-section">
      <h2 className="arrive">De que tipo foram os gastos</h2>
      <div className="kind-bars" aria-hidden="true">
        {kinds.map(({ kind, total }, i) => (
          <i
            key={kind}
            className={chosen === i ? "chosen" : undefined}
            style={{ "--i": i, "--k": `var(--ti${i})`, "--f": Number(total) } as CSSProperties}
            onPointerEnter={() => setChosen(i)}
            onPointerLeave={() => setChosen(null)}
          />
        ))}
      </div>
      <div className={long ? "kind-texts long-money" : "kind-texts"}>
        {kinds.map((item, i) => (
          <div
            key={item.kind}
            className="arrive"
            style={{ "--i": i * 3 + 2, "--k": `var(--ti${i})` } as CSSProperties}
          >
            <b>
              <i />
              {KIND_NAMES[item.kind]}
            </b>
            <strong>
              <MoneyText value={item.total} run={900} delay={200 + i * 260} />
            </strong>
            <small>{shareOf(item.total, spent)}%</small>
          </div>
        ))}
      </div>
    </Scene>
  );
}
