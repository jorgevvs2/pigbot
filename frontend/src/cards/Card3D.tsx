import { useImperativeHandle, useLayoutEffect, useRef, type PointerEvent, type Ref } from "react";
import drawing from "../assets/cartoes/porquinho-em-relevo.svg?raw";
import { MoneyText } from "../ui/MoneyText";
import { Tilt } from "./tilt";
import type { CardView } from "./view";

const PIG_PATHS = [...drawing.matchAll(/ d="([^"]+)"/g)].map(([, d]) => d);

/** Pigbot in relief, as on every card. */
export function Relief() {
  return (
    <svg viewBox="0 0 372 234" preserveAspectRatio="xMaxYMid slice" aria-hidden="true">
      {PIG_PATHS.map((d) => (
        <path key={d} d={d} />
      ))}
    </svg>
  );
}

export function CardBack() {
  return (
    <span className="card-back">
      <i />
      <Relief />
    </span>
  );
}

export interface CardHandle {
  tilt: Tilt;
  element: HTMLElement;
}

interface Props {
  ref?: Ref<CardHandle>;
  card: CardView;
}

/** A card with thickness, that turns to where the mouse is. */
export function Card3D({ ref, card }: Props) {
  const element = useRef<HTMLDivElement>(null);
  const tilt = useRef<Tilt>(null);

  useLayoutEffect(() => {
    const one = new Tilt(element.current!);
    tilt.current = one;
    return () => one.stop();
  }, []);
  useImperativeHandle(ref, () => ({ tilt: tilt.current!, element: element.current! }), []);

  function follow(event: PointerEvent) {
    if (event.pointerType !== "mouse") return;
    const box = element.current!.getBoundingClientRect();
    const x = (event.clientX - box.left) / box.width - 0.5;
    const y = (event.clientY - box.top) / box.height - 0.5;
    tilt.current!.aim({ rx: -y * 26, ry: x * 34, rz: 0, z: 46 }, x * 90);
  }

  return (
    <div
      ref={element}
      className={`card3d card-${card.color}`}
      onPointerMove={follow}
      onPointerLeave={() => tilt.current!.aim()}
    >
      <span className="card-shadow" />
      <span className="card-body">
        <i />
        <i />
        <i />
        <i />
        <i />
        <span className="card-front">
          <Relief />
          <i className="card-shine" />
          <b>{card.name}</b>
          <i className="card-chip" />
          <small>{card.caption}</small>
          <strong>
            <MoneyText value={card.amount} run={700} />
          </strong>
        </span>
        <CardBack />
      </span>
    </div>
  );
}
