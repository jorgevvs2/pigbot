import { useRef, useState } from "react";
import type { KindTotal } from "../../api";
import { motionAllowed } from "../../motion";
import { Scene } from "../../motion/Scene";
import { useOpenPanel } from "../../panels/PanelHost";
import { Icon } from "../../ui/Icon";
import { KindsView } from "./KindsView";
import { CategoriesView, type CategoriesProps } from "./SpendingSection";

interface Props extends CategoriesProps {
  month: string;
  kinds: KindTotal[];
}

/** On the computer, the two charts take turns in the same place. */
export function SpendingCharts({ month, kinds, ...categories }: Props) {
  const openPanel = useOpenPanel();
  const [byKind, setByKind] = useState(false);
  const views = useRef<HTMLDivElement>(null);

  /** There are only two, so both arrows go to the other one, each from its side. */
  function change(side: -1 | 1) {
    setByKind(!byKind);
    if (!motionAllowed()) return;
    views.current!.animate(
      [
        { translate: `${side * 60}px`, opacity: 0 },
        { translate: "0", opacity: 1 },
      ],
      { duration: 420, easing: "cubic-bezier(.2,.8,.2,1)" },
    );
  }
  const label = byKind ? "Ver por categoria" : "Ver por tipo de gasto";

  return (
    <Scene name="home/spending" className="section spending-section">
      <header className="arrive">
        <h2>{byKind ? "De que tipo foram os gastos" : "Para onde o dinheiro vai"}</h2>
        {!byKind && (
          <button
            type="button"
            className="outline-button tap"
            onClick={() => openPanel({ panel: "limits", month })}
          >
            Definir limites
          </button>
        )}
      </header>
      <div className="charts arrive" role="group" aria-label="Gráficos dos gastos">
        <button
          type="button"
          className="chart-arrow to-left"
          aria-label={label}
          onClick={() => change(-1)}
        >
          <Icon name="antes" />
        </button>
        <div ref={views} className="chart-views">
          <div className={byKind ? "away" : undefined} inert={byKind}>
            <CategoriesView {...categories} active={!byKind} />
          </div>
          <div className={byKind ? undefined : "away"} inert={!byKind}>
            <KindsView kinds={kinds} spent={categories.spent} active={byKind} />
          </div>
        </div>
        <button
          type="button"
          className="chart-arrow to-right"
          aria-label={label}
          onClick={() => change(1)}
        >
          <Icon name="proximo" />
        </button>
        <p className="chart-dots" aria-hidden="true">
          <i className={byKind ? undefined : "current"} />
          <i className={byKind ? "current" : undefined} />
        </p>
      </div>
    </Scene>
  );
}
