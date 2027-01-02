import { useEffect, useRef, useState, type Ref } from "react";
import type { MonthData } from "../../api";
import { useOpenPanel } from "../../panels/PanelHost";
import { PigbotWindow, type PigbotHandle } from "../../pigbot/PigbotWindow";
import { remarkText } from "./remark-text";
import { afterTime, ASKING, SILENT, timeOf } from "./speech";

const QUESTION = "Quer ver as novidades?";
/** Nobody would see it speaking now, so it tries again soon. */
const RETRY = 3000;
/** The mouse is still over Pigbot right after "Agora não". */
const QUIET = 1500;

interface Props {
  ref: Ref<PigbotHandle>;
  data: MonthData;
  month: string;
}

/** Pigbot in the window, with the balloon that says what it noticed in the month. */
export function PigbotCorner({ ref, data, month }: Props) {
  const openPanel = useOpenPanel();
  const place = useRef<HTMLDivElement>(null);
  const balloon = useRef<HTMLDivElement>(null);
  const quietUntil = useRef(0);
  const [speech, setSpeech] = useState(SILENT);
  const { remarks, today } = data;
  const count = remarks.length;
  const { visible, asking } = speech;

  useEffect(() => setSpeech(SILENT), [month]);

  useEffect(() => {
    let timer = setTimeout(next, timeOf(speech));
    function next() {
      // Nobody loses a question that they are about to answer.
      if (speech.asking && balloon.current!.matches(":hover, :focus-within")) {
        timer = setTimeout(next, timeOf(speech));
      } else if (!speech.visible && (document.hidden || document.querySelector("dialog[open]"))) {
        timer = setTimeout(next, RETRY);
      } else setSpeech(afterTime(speech, count));
    }
    return () => clearTimeout(timer);
  }, [speech, count]);

  function ask() {
    if (performance.now() < quietUntil.current) return;
    setSpeech((before) => ({ ...before, ...ASKING }));
  }

  /** The buttons go away with the balloon, so the focus goes to Pigbot. */
  function leave() {
    quietUntil.current = performance.now() + QUIET;
    place.current!.querySelector("button")!.focus({ preventScroll: true });
    setSpeech((before) => ({ ...before, visible: false }));
  }

  const remark = remarks[Math.max(0, speech.phrase)] ?? remarks[0];
  const classes = ["balloon", visible && "shown", asking && "asking"];
  return (
    <>
      <div
        ref={place}
        className="window-place arrive i1"
        onPointerEnter={(event) => event.pointerType === "mouse" && ask()}
        onClick={ask}
      >
        <PigbotWindow ref={ref} mood={data.money.mood} />
      </div>
      {/* The notices have the same remarks, so screen readers are not interrupted by them. */}
      <div
        ref={balloon}
        className={classes.filter(Boolean).join(" ")}
        inert={!visible}
        onPointerEnter={(event) => event.pointerType === "mouse" && ask()}
        onClick={(event) => !(event.target as Element).closest("button") && ask()}
      >
        <p>{asking ? QUESTION : remark && remarkText(remark, month, today)}</p>
        {asking && (
          <div>
            <button
              type="button"
              className="balloon-yes"
              onClick={() => {
                leave();
                openPanel({ panel: "notices" });
              }}
            >
              Ver avisos
            </button>
            <button type="button" className="balloon-no" onClick={leave}>
              Agora não
            </button>
          </div>
        )}
      </div>
      <span className="visually-hidden" role="status">
        {visible && asking ? QUESTION : ""}
      </span>
    </>
  );
}
