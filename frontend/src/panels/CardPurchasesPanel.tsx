import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import type { MonthData } from "../api";
import { Card3D, type CardHandle } from "../cards/Card3D";
import { CardPurchases } from "../cards/CardPurchases";
import { CardState } from "../cards/CardState";
import { RESTING, type Turn } from "../cards/tilt";
import type { CardView } from "../cards/view";
import { motionAllowed } from "../motion";
import { animate } from "../motion/animate";

interface Place extends Turn {
  x: number;
  y: number;
  /** Its size, compared with the one in the panel. */
  size: number;
}

const halfway = (x: number) => (x < 0.5 ? 2 * x * x : 1 - (-2 * x + 2) ** 2 / 2);
const LANDED: Place = { x: 0, y: 0, size: 1, ...RESTING };

/** The card inside Card3D does not fill it: the part of the width before it, of it, and above it. */
const BODY = { left: 0.035, width: 0.93, top: 0.66 * 0.038 };

interface Props {
  card: CardView;
  /** The flat card of the page, from where the big one takes off. */
  origin: HTMLElement;
  data: MonthData;
  month: string;
  path: string;
  onClose: () => void;
}

/** The card flies from the page to the panel, and its purchases come out from under it. */
export function CardPurchasesPanel({ card, origin, data, month, path, onClose }: Props) {
  const id = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  const sheet = useRef<HTMLDivElement>(null);
  const slot = useRef<HTMLDivElement>(null);
  const flying = useRef<HTMLDivElement>(null);
  const big = useRef<CardHandle>(null);
  const place = useRef<Place>({ ...LANDED });
  const stop = useRef(() => {});
  const [phase, setPhase] = useState<"" | "shown" | "back">("");

  function put() {
    const { x, y, size, ...turn } = place.current;
    const { style } = flying.current!;
    style.transform = `translate(${x}px,${y}px) scale(${size})`;
    big.current!.element.style.perspective = `${900 / size}px`;
    big.current!.tilt.place(turn);
  }

  /** Where the card of the page is now, seen from the place of the big one. */
  function home(): Place {
    const from = origin.getBoundingClientRect();
    const { offsetLeft, offsetTop, offsetWidth } = flying.current!;
    const width = from.width / BODY.width;
    return {
      x: from.left - width * BODY.left - offsetLeft,
      y: from.top - width * BODY.top - offsetTop,
      size: width / offsetWidth,
      rx: 0,
      ry: -360,
      rz: 0,
      z: 0,
    };
  }

  function fly(ms: number, to: () => Place, onEnd: () => void) {
    const start = { ...place.current };
    stop.current = animate(
      ms,
      (t) => {
        const end = to();
        for (const key of Object.keys(start) as (keyof Place)[]) {
          place.current[key] = start[key] + (end[key] - start[key]) * t;
        }
        place.current.y -= 36 * Math.sin(Math.PI * t);
        put();
      },
      { ease: halfway, onEnd },
    );
  }

  useLayoutEffect(() => {
    const element = dialog.current!;
    if (!element.open) element.showModal();
    const { offsetLeft, offsetTop, offsetWidth } = slot.current!;
    Object.assign(flying.current!.style, {
      left: `${innerWidth - sheet.current!.offsetWidth + offsetLeft}px`,
      top: `${offsetTop}px`,
      width: `${offsetWidth}px`,
      transformOrigin: "0 0",
    });
    const frame = requestAnimationFrame(() => setPhase("shown"));
    const small = origin;
    if (motionAllowed()) {
      place.current = home();
      put();
      // The small one only leaves the page when the other is already over it.
      small.style.visibility = "hidden";
      fly(
        900,
        () => LANDED,
        () => {
          big.current!.tilt.aim();
          big.current!.tilt.flash();
        },
      );
    }
    return () => {
      cancelAnimationFrame(frame);
      stop.current();
      small.style.visibility = "";
    };
    // The flight starts once, when the panel opens.
  }, []);

  useEffect(() => {
    const element = dialog.current!;
    const settle = () => phase === "shown" && innerWidth < 820 && element.close();
    addEventListener("resize", settle);
    return () => removeEventListener("resize", settle);
  }, [phase]);

  function close() {
    if (phase === "back") return;
    if (!motionAllowed()) return dialog.current!.close();
    stop.current();
    Object.assign(place.current, big.current!.tilt.turn);
    setPhase("back");
    fly(800, home, () => {
      // The browser gives the focus back to the card, but only if it can be seen.
      origin.style.visibility = "";
      dialog.current?.close();
    });
  }

  return (
    <dialog
      ref={dialog}
      className={`side-panel card-panel ${phase}`}
      aria-labelledby={id}
      onCancel={(event) => {
        event.preventDefault();
        close();
      }}
      onClose={onClose}
      onClick={(event) => event.target === dialog.current && close()}
    >
      <div ref={sheet} className="card-sheet">
        <header>
          <h2 id={id}>{card.voucher ? "Vale Alelo" : card.name}</h2>
          <button type="button" className="text-button" onClick={close}>
            Fechar
          </button>
        </header>
        <div ref={slot} className="card-slot" />
        <CardState card={card} />
        <CardPurchases
          card={card}
          data={data}
          month={month}
          limit={6}
          path={path}
          onLeave={() => dialog.current?.close()}
        />
      </div>
      <div ref={flying} className="flying-card">
        <Card3D ref={big} card={card} />
      </div>
    </dialog>
  );
}
