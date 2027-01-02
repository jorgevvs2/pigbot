import { useGet, type Notices } from "../api";
import { useOpenPanel } from "../panels/PanelHost";
import { plural } from "../text";
import { Icon } from "../ui/Icon";

/** The number only counts what needs someone, and goes down when it is solved. */
export function NoticesBell() {
  const openPanel = useOpenPanel();
  const pending = useGet<Notices>("notices").data?.pending.length ?? 0;
  return (
    <button
      type="button"
      className="notices-bell tap"
      aria-haspopup="dialog"
      aria-label={pending ? `Avisos, ${plural(pending, "precisa", "precisam")} de vocês` : "Avisos"}
      onClick={() => openPanel({ panel: "notices" })}
    >
      <Icon name="sino" />
      {pending > 0 && <i aria-hidden="true">{pending}</i>}
    </button>
  );
}
