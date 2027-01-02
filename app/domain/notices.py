"""What the bell tells: the bills that cannot wait, and what changed in the month."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum

from app.domain.bills import Bill
from app.domain.months import due_date, first_day

DAYS_AHEAD = 5


class ChangeKind(StrEnum):
    INVOICE_PAID = "invoice_paid"
    SAVED = "saved"
    SALARY_RECEIVED = "salary_received"


@dataclass(frozen=True)
class Change:
    kind: ChangeKind
    name: str | None  # The card, the goal or the salary. None when it was saved without a goal.
    amount: Decimal
    date: date
    saved_from: str | None = None


def pending_bills(bills: Iterable[Bill], today: date) -> list[Bill]:
    """Late first, and then the ones due in a few days."""
    limit = today + timedelta(days=DAYS_AHEAD)
    pending = {
        bill.key: bill
        for bill in bills
        if not bill.paid and (bill.late or (bill.due_on is not None and bill.due_on <= limit))
    }
    return sorted(
        pending.values(),
        key=lambda b: (not b.late, b.due_on or due_date(b.month, 31), b.name, b.key),
    )


def month_changes(changes: Iterable[Change], today: date) -> list[Change]:
    """From the newest. What has a day still to come did not happen yet."""
    recent = (change for change in changes if first_day(today) <= change.date <= today)
    return sorted(recent, key=lambda change: change.date, reverse=True)
