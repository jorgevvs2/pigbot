"""Puts together the notices of the site, which are always about today."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.bills import month_bills
from app.domain.goals import savings_history
from app.domain.insights import find_remarks
from app.domain.money import money_timeline
from app.domain.months import add_months, first_day
from app.domain.notices import Change, ChangeKind, month_changes, pending_bills
from app.domain.schedule import counted_occurrence
from app.persistence import repository
from app.persistence.models import CategoryLimit, Settlement
from app.web import schemas
from app.web.month import invoices_until, salaries_of


def notices_out(db: Session, today: date) -> schemas.NoticesOut:
    month = first_day(today)
    # A bill of the first days of the next month may already be close.
    months = (month, add_months(month, 1))
    entries = repository.load_entries(db)
    settled = repository.load_confirmations(db, Settlement)
    goals = repository.load_goals(db)
    cards = repository.load_cards(db)
    limits = {row.category: row.amount for row in db.scalars(select(CategoryLimit))}
    names = {card.payment_method: card.name for card in cards}
    invoices = invoices_until(
        entries, cards, repository.load_invoice_payments(db), months[-1], today
    )
    counted = [
        (entry, scheduled)
        for entry in entries
        if (scheduled := counted_occurrence(entry, month)) is not None
    ]

    bills = [
        bill
        for one in months
        for bill in month_bills(entries, settled, invoices, names, one, today)
    ]
    changes = [
        Change(
            ChangeKind.INVOICE_PAID,
            names.get(invoice.card, invoice.card),
            invoice.total,
            invoice.paid_on,
        )
        for invoice in invoices
        if invoice.paid_on is not None and invoice.total > 0
    ]
    changes += [
        Change(
            ChangeKind.SAVED,
            goals[saving.category].name if saving.category in goals else None,
            saving.amount,
            saving.date,
            saving.saved_from,
        )
        for saving in savings_history(entries, set(settled), month)
    ]
    changes += [
        Change(ChangeKind.SALARY_RECEIVED, salary.description, salary.amount, salary.due_date)
        for salary in salaries_of(counted, month, today)
    ]
    timeline = money_timeline(entries, set(settled), month, today)
    return schemas.NoticesOut(
        today=today,
        pending=[schemas.BillOut.model_validate(bill) for bill in pending_bills(bills, today)],
        remarks=[
            schemas.RemarkOut.model_validate(remark)
            for remark in find_remarks(month, timeline, limits, today)
        ],
        changes=[
            schemas.ChangeOut.model_validate(change) for change in month_changes(changes, today)
        ],
    )
