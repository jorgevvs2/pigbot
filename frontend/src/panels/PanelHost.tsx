import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import { BillsPanel } from "./BillsPanel";
import { EntryPanel } from "./EntryPanel";
import { LimitsPanel } from "./LimitsPanel";
import { NoticesPanel } from "./NoticesPanel";
import { SalaryPanel } from "./SalaryPanel";

/** The panels that more than one page opens. */
export type PanelRequest =
  | { panel: "entry"; entryId?: string; month: string }
  | { panel: "salary"; month: string }
  | { panel: "limits"; month: string }
  | { panel: "bills"; month: string }
  | { panel: "notices" };

const OpenPanel = createContext<(request: PanelRequest) => void>(() => {});
export const useOpenPanel = () => useContext(OpenPanel);

export function PanelHost({ children }: { children: ReactNode }) {
  const [request, setRequest] = useState<PanelRequest | null>(null);
  const close = useCallback(() => setRequest(null), []);
  return (
    <OpenPanel value={setRequest}>
      {children}
      {request?.panel === "entry" && <EntryPanel {...request} onClose={close} />}
      {request?.panel === "salary" && <SalaryPanel {...request} onClose={close} />}
      {request?.panel === "limits" && <LimitsPanel {...request} onClose={close} />}
      {request?.panel === "bills" && <BillsPanel {...request} onClose={close} />}
      {request?.panel === "notices" && <NoticesPanel onClose={close} />}
    </OpenPanel>
  );
}
