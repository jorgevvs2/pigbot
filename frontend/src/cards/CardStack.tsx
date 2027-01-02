import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { motionAllowed } from "../motion";
import { useArrived } from "../motion/Scene";
import { MoneyText } from "../ui/MoneyText";
import { CardBack, Relief } from "./Card3D";
import { bringToFront } from "./stack";
import { describe, type CardView } from "./view";

const TURNING = 950;

interface Props {
  cards: CardView[];
  className: string;
  /** How much of a card shows when another one is over it, in % of its height. */
  shown?: number;
  /** With it, a press opens the card. Without it, the card comes to the front. */
  onOpen?: (card: CardView, element: HTMLElement) => void;
  /** A press on the card that is already in front. */
  onOpenFront?: (card: CardView, element: HTMLElement) => void;
  /** The one that rises a little, because its line in the list is under the mouse. */
  raised?: string | null;
  /** What goes below, about the card in front. */
  children?: (front: CardView) => ReactNode;
}

export function CardStack(props: Props) {
  const { cards, className, shown = 33.4, onOpen, onOpenFront, raised, children } = props;
  const [chosen, setChosen] = useState<string[]>([]);
  const deck = useRef<HTMLDivElement>(null);
  const turning = useRef(new Set<string>());
  const timer = useRef(0);
  const arrived = useArrived();
  const [late] = useState(() => !arrived);

  // The first one starts in front and the last one, the voucher, at the back.
  const ids = cards.map((card) => card.id);
  const start = [...ids.slice(-1), ...ids.slice(1, -1), ...ids.slice(0, 1)];
  const order = chosen.reduce(bringToFront, ids.length > 1 ? start : ids);
  const last = order.length - 1;
  const front = cards.find((card) => card.id === order[last]);
  const elementOf = (id: string) =>
    deck.current!.querySelector<HTMLElement>(`[data-id="${CSS.escape(id)}"]`)!;

  useEffect(() => () => clearTimeout(timer.current), []);

  useEffect(() => {
    if (!late || !arrived || !motionAllowed()) return;
    for (const [index, id] of order.entries()) {
      elementOf(id).animate(
        [
          { transform: `translateY(${index * shown + 60}%) scale(.92)`, opacity: 0 },
          { transform: `translateY(${index * shown}%)`, opacity: 1 },
        ],
        {
          duration: 650,
          delay: index * 130,
          easing: "cubic-bezier(.2,.9,.2,1)",
          fill: "backwards",
        },
      );
    }
    // Only when it gets to the screen.
  }, [arrived]);

  function press(card: CardView, element: HTMLElement) {
    if (onOpen) onOpen(card, element);
    else if (onOpenFront && order[last] === card.id) {
      if (!turning.current.has(card.id)) onOpenFront(card, element);
    } else choose(card.id);
  }

  function choose(id: string) {
    if (order[last] === id || turning.current.has(id)) return;
    const finish = () => setChosen((before) => bringToFront([...new Set([...before, id])], id));
    if (!motionAllowed()) return finish();
    turning.current.add(id);
    const from = order.indexOf(id) * shown;
    const to = last * shown;
    // Leaves the deck, turns once in the air and lands in front.
    const flight = elementOf(id).animate(
      [
        { transform: `perspective(1100px) translateY(${from}%) rotateY(0) rotateZ(0)` },
        {
          transform: `perspective(1100px) translateY(${from - 42}%) rotateY(120deg) rotateZ(-7deg) scale(1.04)`,
          offset: 0.4,
          easing: "ease-in-out",
        },
        {
          transform: `perspective(1100px) translateY(${to - 7}%) rotateY(330deg) rotateZ(3deg) scale(1.06)`,
          offset: 0.78,
          easing: "ease-out",
        },
        { transform: `perspective(1100px) translateY(${to}%) rotateY(360deg) rotateZ(0)` },
      ],
      { duration: TURNING, easing: "ease-in-out" },
    );
    flight.onfinish = flight.oncancel = () => turning.current.delete(id);
    timer.current = window.setTimeout(finish, 400);
  }

  return (
    <div className={className}>
      <div
        ref={deck}
        className="deck"
        style={
          {
            "--shown": `${shown}%`,
            aspectRatio: `350 / ${230 + 2.22 * shown * last}`,
          } as CSSProperties
        }
      >
        {cards.map((card) => {
          const position = order.indexOf(card.id);
          const classes = [
            `card-${card.color}`,
            position < last && "behind",
            raised === card.id && "raised",
          ];
          return (
            <button
              key={card.id}
              type="button"
              data-id={card.id}
              className={classes.filter(Boolean).join(" ")}
              style={{ "--pos": position, zIndex: position } as CSSProperties}
              aria-pressed={onOpen ? undefined : position === last}
              aria-label={`${describe(card)}${onOpen ? ". Abrir" : onOpenFront && position === last ? ". Ver compras" : ""}`}
              onClick={(event) => press(card, event.currentTarget)}
            >
              <span className="card-front">
                <Relief />
                <b>{card.name}</b>
                <small className="deck-state">{card.short}</small>
                <strong className="deck-amount">
                  <MoneyText value={card.amount} />
                </strong>
                <i className="card-chip" />
                <small className="front-only">{card.caption}</small>
                <strong className="front-only">
                  <MoneyText value={card.amount} />
                </strong>
              </span>
              <CardBack />
            </button>
          );
        })}
      </div>
      {front && children && (
        <div key={front.id} className="deck-below">
          {children(front)}
        </div>
      )}
    </div>
  );
}
