import { useRef, type ReactNode } from "react";
import { useNavigate } from "react-router";
import { useGet, type Bill, type NoticeChange, type Notices } from "../api";
import { REMARK_ICONS, remarkNotice } from "../pages/home/remark-text";
import { pathOf, pathOfCard } from "../routes";
import { iconOfBill, lookOf } from "../ui/categories";
import { CategoryIcon } from "../ui/CategoryIcon";
import type { IconName } from "../ui/icons";
import { SidePanel, type PanelHandle } from "../ui/SidePanel";
import { changeText, pendingText, type NoticeText } from "./notice-text";
import { useOpenPanel } from "./PanelHost";

const CHANGE_ICONS: Record<NoticeChange["kind"], IconName> = {
  invoice_paid: "cartoesC",
  saved: "cofre",
  salary_received: "dinheiro",
};

export function NoticesPanel({ onClose }: { onClose: () => void }) {
  const panel = useRef<PanelHandle>(null);
  const navigate = useNavigate();
  const openPanel = useOpenPanel();
  const { data, error, refetch } = useGet<Notices>("notices");
  const leaveTo = (next: () => void) => panel.current!.close(next);

  function linkOf(bill: Bill, today: string): ReactNode {
    if (bill.kind === "invoice") {
      return (
        <NoticeLink
          onClick={() => leaveTo(() => void navigate(pathOfCard(bill.month, bill.card!)))}
        >
          Ver fatura
        </NoticeLink>
      );
    }
    // The bills of a month that is over show in the current one while they are late.
    const month = bill.late ? today.slice(0, 7) : bill.month;
    return (
      <NoticeLink onClick={() => leaveTo(() => openPanel({ panel: "bills", month }))}>
        Ver contas
      </NoticeLink>
    );
  }

  return (
    <SidePanel ref={panel} title="Avisos" onClose={onClose}>
      <p className="support">Tudo o que o Pigbot reparou e o que mudou no sistema.</p>
      {data && (
        <div className="notices">
          {data.pending.length > 0 && (
            <section>
              <h3 className="late">Precisa de vocês</h3>
              <ul>
                {data.pending.map((bill) => (
                  <Notice
                    key={bill.key}
                    late={bill.late}
                    category="Dinheiro"
                    icon={
                      bill.kind === "invoice"
                        ? "cartoesC"
                        : (iconOfBill(bill.name) ?? lookOf(bill.category ?? "Outras").icon)
                    }
                    text={pendingText(bill, data.today)}
                    link={linkOf(bill, data.today)}
                  />
                ))}
              </ul>
            </section>
          )}
          {data.remarks.length > 0 && (
            <section>
              <h3>O Pigbot reparou</h3>
              <ul>
                {data.remarks.map((remark) => (
                  <Notice
                    key={`${remark.kind}/${remark.category}`}
                    category={remark.category ?? "Dinheiro"}
                    icon={REMARK_ICONS[remark.kind]}
                    text={remarkNotice(remark, data.today)}
                  />
                ))}
              </ul>
            </section>
          )}
          {data.changes.length > 0 && (
            <section>
              <h3>O que mudou</h3>
              <ul>
                {data.changes.map((change, index) => (
                  <Notice
                    key={index}
                    category="Dinheiro"
                    icon={CHANGE_ICONS[change.kind]}
                    text={changeText(change, data.today)}
                    link={
                      change.kind === "saved" && (
                        <NoticeLink
                          onClick={() =>
                            leaveTo(() => void navigate(pathOf(data.today.slice(0, 7), "metas")))
                          }
                        >
                          Ver metas
                        </NoticeLink>
                      )
                    }
                  />
                ))}
              </ul>
            </section>
          )}
          {!data.pending.length && !data.remarks.length && !data.changes.length && (
            <p>Nenhum aviso por enquanto.</p>
          )}
        </div>
      )}
      {!data && error && (
        <div role="alert">
          <p>Não deu para carregar os avisos.</p>
          <button type="button" className="text-button" onClick={() => void refetch()}>
            Tentar de novo
          </button>
        </div>
      )}
    </SidePanel>
  );
}

interface NoticeProps {
  category: string;
  icon?: IconName;
  late?: boolean;
  text: NoticeText;
  link?: ReactNode;
}

function Notice({ category, icon, late, text, link }: NoticeProps) {
  return (
    <li className={late ? "urgent" : undefined}>
      <CategoryIcon category={category} icon={icon} />
      <div>
        <b>{text.title}</b>
        <small>{text.detail}</small>
      </div>
      {link}
    </li>
  );
}

function NoticeLink({ onClick, children }: { onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" className="text-button" onClick={onClick}>
      {children}
    </button>
  );
}
