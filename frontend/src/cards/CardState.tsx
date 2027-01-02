import type { CSSProperties } from "react";
import { StatusPill } from "../ui/StatusPill";
import type { CardView } from "./view";

interface Props {
  card: CardView;
  className?: string;
}

export function CardState({ card, className = "" }: Props) {
  return (
    <div className={`card-state ${className}`}>
      <p>
        {card.status && <StatusPill status={card.status} />}
        <span>{card.text}</span>
      </p>
      {!!card.progress && (
        <span className="deadline" style={{ "--p": card.progress } as CSSProperties}>
          <i />
        </span>
      )}
      <small>{card.detail}</small>
    </div>
  );
}
