from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.clock import local_today
from app.main import app
from app.persistence.models import InvoicePayment
from tests.api_helpers import add, add_card

pytestmark = pytest.mark.usefixtures("october_18")


def notices(client: TestClient) -> dict:
    response = client.get("/api/notices")
    assert response.status_code == 200, response.text
    return response.json()


def pending(client: TestClient) -> list[tuple]:
    return [(b["name"], b["due_on"], b["late"]) for b in notices(client)["pending"]]


def changes(client: TestClient) -> list[tuple]:
    found = notices(client)["changes"]
    return [(c["kind"], c["name"], c["amount"], c["date"]) for c in found]


def today_is(day: date) -> None:
    app.dependency_overrides[local_today] = lambda: day


def test_bills_late_or_due_within_five_days_are_pending(client: TestClient) -> None:
    add(client, kind="fixed", description="Em cinco dias", day=23)
    add(client, kind="fixed", description="Em seis dias", day=24)
    add(client, kind="fixed", description="Hoje", day=18)
    add(client, kind="fixed", description="Atrasada", day=17)
    add(client, kind="fixed", description="Paga", day=16, settled=True)

    assert pending(client) == [
        ("Atrasada", "2026-10-17", True),
        ("Hoje", "2026-10-18", False),
        ("Em cinco dias", "2026-10-23", False),
    ]


def test_a_late_bill_of_another_month_is_pending_once(client: TestClient) -> None:
    add(
        client,
        kind="fixed",
        description="Antiga",
        start_month="2026-08",
        total_months=1,
        day=10,
    )
    assert pending(client) == [("Antiga", "2026-08-10", True)]


@pytest.mark.parametrize(
    ("today", "start_month", "due"),
    [
        (date(2026, 10, 30), "2026-11", "2026-11-04"),
        (date(2026, 12, 30), "2027-01", "2027-01-04"),
    ],
)
def test_the_first_bills_of_the_next_month_are_pending(
    client: TestClient, today: date, start_month: str, due: str
) -> None:
    today_is(today)
    add(client, kind="fixed", description="Aluguel", start_month=start_month, day=4)
    add(client, kind="fixed", description="Água", start_month=start_month, day=5)
    assert pending(client) == [("Aluguel", due, False)]


def test_invoices_are_pending_only_with_dates_or_after_their_month(client: TestClient) -> None:
    add_card(client, "Nubank", 8, 22)
    add_card(client, "Viagens", None, None)
    add(client, payment_method="Nubank", day=22)
    add(client, payment_method="Viagens", day=20)
    assert pending(client) == [("Nubank", "2026-10-22", False)]

    today_is(date(2026, 11, 1))
    assert pending(client) == [("Nubank", "2026-10-22", True), ("Viagens", None, True)]


def test_paying_takes_the_bill_out(client: TestClient) -> None:
    bill = add(client, kind="fixed", day=16)
    path = f"/api/entries/{bill['id']}/settlements/2026-10"
    assert client.put(path, json={"settled": True}).is_success
    assert pending(client) == []


def test_changes_of_the_month_from_the_newest(client: TestClient, db: Session) -> None:
    add_card(client, "Nubank", 8, 15)
    add(client, payment_method="Nubank", day=15, amount="520")
    db.add(
        InvoicePayment(payment_method="Nubank", month=date(2026, 10, 1), paid_on=date(2026, 10, 14))
    )
    db.commit()
    add(client, kind="fixed_income", description="Salário", category="Salário", day=5)
    add(client, kind="fixed_income", description="Futuro", category="Salário", day=20)
    saving = {"kind": "contribution", "category": "Meta: Viagem", "payment_method": "Itaú"}
    add(client, **saving, day=10, amount="200", saved_from="Conta do Itaú", settled=True)
    add(client, **saving, day=11, amount="300")
    add(client, **saving, day=10, start_month="2026-09", settled=True)

    found = notices(client)["changes"]
    goal = next(c["name"] for c in found if c["kind"] == "saved")
    assert changes(client) == [
        ("invoice_paid", "Nubank", "520.00", "2026-10-14"),
        ("saved", goal, "200.00", "2026-10-10"),
        ("salary_received", "Salário", "100.00", "2026-10-05"),
    ]
    assert [c["saved_from"] for c in found] == [None, "Conta do Itaú", None]


def test_an_invoice_paid_on_an_unknown_or_older_day_is_not_a_change(
    client: TestClient, db: Session
) -> None:
    for name, paid_on in (("Nubank", None), ("Itaú", date(2026, 9, 30))):
        add_card(client, name, 8, 15)
        add(client, payment_method=name, day=15)
        db.add(InvoicePayment(payment_method=name, month=date(2026, 10, 1), paid_on=paid_on))
    db.commit()
    assert changes(client) == []


def test_saving_without_a_goal_has_no_name(client: TestClient) -> None:
    add(
        client,
        kind="contribution",
        category="Guardado sem meta",
        payment_method="Itaú",
        settled=True,
    )
    assert changes(client) == [("saved", None, "100.00", "2026-10-10")]


def test_remarks_are_the_ones_of_the_current_month(client: TestClient) -> None:
    add(client, kind="fixed_income", category="Salário", day=5, amount="1300")
    found = notices(client)
    assert found["today"] == "2026-10-18"
    assert [(r["kind"], r["amount"]) for r in found["remarks"]] == [("per_day", "100.00")]


def test_an_empty_site_has_no_notices(client: TestClient) -> None:
    found = notices(client)
    assert (found["pending"], found["changes"]) == ([], [])
