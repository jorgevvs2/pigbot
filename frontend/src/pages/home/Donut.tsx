import { useEffect, useRef } from "react";
import { animate, easeInOut } from "../../motion/animate";
import { useArrived } from "../../motion/Scene";

const INNER = 145;
const OUTER = 235;
/** Eases out going a little beyond the end. */
const spring = (x: number) => 1 + 2.4 * (x - 1) ** 3 + 1.4 * (x - 1) ** 2;

export interface DonutSlice {
  id: string;
  /** Only to draw. */
  value: number;
  color: string;
}

interface Props {
  slices: DonutSlice[];
  chosen: string;
  /** Draws itself again each time it comes to the screen. */
  active?: boolean;
  onChoose?: (id: string) => void;
}

interface Shape {
  value: number;
  radius: number;
}

function pathOfSlice(from: number, to: number, radius: number): string {
  const large = to - from > Math.PI ? 1 : 0;
  const at = (r: number, angle: number) =>
    `${(r * Math.cos(angle)).toFixed(2)} ${(r * Math.sin(angle)).toFixed(2)}`;
  return `M${at(radius, from)}A${radius} ${radius} 0 ${large} 1 ${at(radius, to)}L${at(INNER, to)}A${INNER} ${INNER} 0 ${large} 0 ${at(INNER, from)}Z`;
}

/** The list next to it has the same numbers, so this is only a drawing. */
export function Donut({ slices, chosen, active = true, onChoose }: Props) {
  const arrived = useArrived();
  const drawing = useRef<SVGSVGElement>(null);
  const shapes = useRef(new Map<string, Shape>());
  const turn = useRef(arrived && active ? 1 : 0);
  const wasActive = useRef(active);

  function draw() {
    const all = [...shapes.current.values()].reduce((sum, { value }) => sum + value, 0) || 1;
    let angle = -Math.PI / 2;
    for (const path of drawing.current!.querySelectorAll("path")) {
      const { value, radius } = shapes.current.get(path.dataset.slice!) ?? {
        value: 0,
        radius: OUTER,
      };
      const end = angle + (value / all) * Math.PI * 2 * Math.min(0.99999, turn.current);
      path.setAttribute("d", value > 0 ? pathOfSlice(angle, end, radius) : "");
      angle = end;
    }
  }

  const key = slices.map(({ id, value }) => `${id}:${value}`).join();
  useEffect(() => {
    const phone = matchMedia("(max-width: 819px)").matches;
    const targets = slices.map(({ id, value }) => ({
      id,
      from: shapes.current.get(id) ?? { value, radius: OUTER },
      to: { value, radius: id === chosen ? (phone ? 260 : 246) : OUTER },
    }));
    return animate(
      500,
      (x) => {
        shapes.current = new Map(
          targets.map(({ id, from, to }) => [
            id,
            {
              value: Math.max(0, from.value + (to.value - from.value) * x),
              radius: from.radius + (to.radius - from.radius) * x,
            },
          ]),
        );
        draw();
      },
      { ease: spring },
    );
  }, [key, chosen]);

  useEffect(() => {
    const back = active && !wasActive.current;
    wasActive.current = active;
    if (back) turn.current = 0;
    if (!arrived || !active || turn.current === 1) return;
    return animate(
      1300,
      (x) => {
        turn.current = x;
        draw();
      },
      { ease: easeInOut, delay: 150 },
    );
  }, [arrived, active]);

  return (
    <svg ref={drawing} viewBox="-262 -262 524 524" aria-hidden="true">
      {slices.map(({ id, color }) => (
        <path
          key={id}
          data-slice={id}
          className={id === chosen ? "chosen" : undefined}
          style={{ fill: color }}
          onClick={() => matchMedia("(max-width: 819px)").matches && onChoose?.(id)}
        />
      ))}
    </svg>
  );
}
