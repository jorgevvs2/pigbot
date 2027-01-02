from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.cli import set_user
from app.clock import local_today
from app.domain.invoices import UNKNOWN_DAY
from app.domain.money import money_timeline
from app.main import app
from app.persistence import repository
from app.persistence.models import (
    Card,
    CategoryLimit,
    Entry,
    Goal,
    InvestmentConfig,
    InvoicePayment,
    Reimbursement,
    Settlement,
)
from tests.api_helpers import add, add_card, month, new_card, payload


def test_every_private_route_requires_login(anonymous: TestClient) -> None:
    paths = [
        "me",
        "options",
        "entries",
        "months/2027-01",
        "years/2027/overview",
        "goals",
        "voucher",
        "notices",
    ]
    for path in paths:
        assert anonymous.get(f"/api/{path}").status_code == 401, path
    assert anonymous.post("/api/entries", json=payload()).status_code == 401
    entry = f"/api/entries/{uuid4()}"
    assert anonymous.delete(entry).status_code == 401
    assert anonymous.put(f"{entry}/reimbursements/2027-01", json={}).status_code == 401
    assert anonymous.delete("/api/goals/Meta: Casa").status_code == 401
    assert anonymous.post("/api/goals", json={"name": "X", "target": None}).status_code == 401
    assert anonymous.put(entry, json=payload()).status_code == 401
    assert anonymous.put("/api/limits/Lazer", json={"amount": "1"}).status_code == 401


def test_wrong_password_is_rejected(client: TestClient) -> None:
    for username in ("ana", "ninguem"):
        response = client.post("/api/login", json={"username": username, "password": "errada"})
        assert response.status_code == 401


def test_logout_ends_the_session(client: TestClient) -> None:
    token = client.cookies["pigbot_session"]
    client.post("/api/logout")
    with TestClient(app, cookies={"pigbot_session": token}) as other:
        assert other.get("/api/me").status_code == 401


def test_changing_the_password_ends_open_sessions(client: TestClient, db: Session) -> None:
    assert set_user(db, "ana", None, "outra-senha") is False
    assert client.get("/api/me").status_code == 401


def test_short_password_is_refused(client: TestClient, db: Session) -> None:
    with pytest.raises(ValueError, match="pelo menos 8 caracteres"):
        set_user(db, "ana", None, "1234567")
    assert client.get("/api/me").status_code == 200
    assert set_user(db, "ana", None, "12345678") is False


def test_month_tells_when_each_entry_was_registered(client: TestClient) -> None:
    for description, day in (("primeiro", 28), ("segundo", 3)):
        client.post("/api/entries", json=payload(description=description, day=day))

    by_time = sorted(month(client)["movements"], key=lambda o: o["created_at"])

    assert [o["description"] for o in by_time] == ["primeiro", "segundo"]


def test_entry_keeps_the_day_it_happened(client: TestClient) -> None:
    data = payload(payment_method="Nubank", occurred_on="2026-12-20")
    assert client.post("/api/entries", json=data).status_code == 201

    [item] = month(client, "2026-12")["movements"]
    assert (item["occurred_on"], item["due_date"]) == ("2026-12-20", "2027-01-10")

    client.put(f"/api/entries/{data['id']}", json=data | {"occurred_on": None})
    assert month(client)["movements"][0]["occurred_on"] is None


@pytest.mark.parametrize(
    "changes", [{"kind": "fixed", "occurred_on": "2026-12-20"}, {"occurred_on": "0206-12-20"}]
)
def test_invalid_day_of_an_entry_is_refused(client: TestClient, changes: dict[str, Any]) -> None:
    assert client.post("/api/entries", json=payload(**changes)).status_code == 422


def test_creating_the_same_entry_twice_keeps_one(client: TestClient) -> None:
    data = payload(settled=True)

    assert client.post("/api/entries", json=data).status_code == 201
    assert client.post("/api/entries", json=data).status_code == 201

    assert len(client.get("/api/entries").json()) == 1
    [item] = month(client)["movements"]
    assert (item["amount"], item["settled"]) == ("0.10", True)


def test_money_is_exact(client: TestClient) -> None:
    for amount in ("0.10", "0.20"):
        client.post("/api/entries", json=payload(amount=amount))
    assert month(client)["money"]["spent"] == "0.30"


def test_settling_is_idempotent_and_reversible(client: TestClient) -> None:
    data = payload(kind="fixed")
    client.post("/api/entries", json=data)
    url = f"/api/entries/{data['id']}/settlements/2027-03"

    for settled in (True, True, False, False, True):
        assert client.put(url, json={"settled": settled}).status_code == 204
        assert month(client, "2027-03")["movements"][0]["settled"] is settled
    assert month(client, "2027-02")["movements"][0]["settled"] is False


def test_cannot_settle_a_month_outside_the_schedule(client: TestClient) -> None:
    data = payload()
    client.post("/api/entries", json=data)
    response = client.put(f"/api/entries/{data['id']}/settlements/2027-02", json={"settled": True})
    assert response.status_code == 422


def test_shortening_an_entry_forgets_later_settlements(client: TestClient) -> None:
    data = payload(kind="fixed")
    client.post("/api/entries", json=data)
    for value in ("2027-01", "2027-03"):
        client.put(f"/api/entries/{data['id']}/settlements/{value}", json={"settled": True})

    response = client.put(f"/api/entries/{data['id']}", json=data | {"total_months": 2})

    assert response.json()["last_month"] == "2027-02"
    assert response.json()["settled_count"] == 1


def test_editing_keeps_the_pix_id(client: TestClient, db: Session) -> None:
    data = payload()
    client.post("/api/entries", json=data)
    pix_id = "E1823612020261230143512345678901"
    db.execute(update(Entry).values(pix_id=pix_id))
    db.commit()

    response = client.put(f"/api/entries/{data['id']}", json=data | {"description": "Feira"})

    assert response.json()["description"] == "Feira"
    assert "pix_id" not in response.json()
    assert db.scalars(select(Entry.pix_id)).one() == pix_id


def test_deleting_an_entry(client: TestClient) -> None:
    data = payload(settled=True)
    client.post("/api/entries", json=data)
    assert client.delete(f"/api/entries/{data['id']}").status_code == 204
    assert client.delete(f"/api/entries/{data['id']}").status_code == 404
    assert month(client)["movements"] == []


@pytest.mark.parametrize(
    "changes",
    [
        {"amount": "0"},
        {"amount": "-5"},
        {"amount": "1.234"},
        {"amount": "NaN"},
        {"description": "   "},
        {"day": 32},
        {"category": "Inventada"},
        {"category": "Salário"},
        {"payment_method": None},
        {"kind": "installment"},
        {"kind": "installment", "total_months": 3, "paid_before": 3},
        {"total_months": 3},
        {"kind": "income", "category": "Salário", "person": "Vizinho"},
        {"kind": "contribution", "category": "Mercado"},
        {"kind": "contribution", "category": "Meta: Inexistente"},
        {"kind": "investment", "category": "Mercado"},
        {"start_month": "2027-13"},
    ],
)
def test_invalid_entries_are_rejected(client: TestClient, changes: dict[str, Any]) -> None:
    assert client.post("/api/entries", json=payload(**changes)).status_code == 422
    assert client.get("/api/entries").json() == []


def test_installments_show_their_number(client: TestClient) -> None:
    client.post(
        "/api/entries", json=payload(kind="installment", total_months=12, paid_before=5, day=31)
    )
    [item] = month(client, "2027-02")["movements"]
    assert (item["installment"], item["total_months"]) == (7, 12)
    assert item["due_date"] == "2027-02-28"


def test_limits(client: TestClient) -> None:
    client.post("/api/entries", json=payload())
    client.put("/api/limits/Mercado", json={"amount": "900"})
    assert month(client)["spending"][0] == {
        "category": "Mercado",
        "spent": "0.10",
        "limit": "900.00",
        "remaining": "899.90",
    }
    client.put("/api/limits/Mercado", json={"amount": None})
    assert month(client)["spending"][0]["limit"] is None
    assert client.put("/api/limits/Salário", json={"amount": "1"}).status_code == 422


def test_voucher(client: TestClient) -> None:
    assert month(client)["vale"] is None
    config = {
        "start_month": "2027-01",
        "opening_balance": "10",
        "monthly_credit": "100",
        "credit_day": 23,
    }
    client.put("/api/voucher", json=config)
    client.put("/api/voucher/2027-01", json={"amount": "90", "received": True})
    assert month(client, "2027-02")["vale"]["carried"] == "100.00"
    assert month(client, "2027-02")["vale"]["credit"] == "100.00"


def test_goals_count_only_confirmed_savings(client: TestClient) -> None:
    saving = {"kind": "contribution", "category": "Meta: Casa", "payment_method": None}
    client.post("/api/entries", json=payload(**saving, amount="50", settled=True))
    client.post("/api/entries", json=payload(**saving, amount="70"))
    client.put("/api/goals/Meta: Casa", json={"name": "Apartamento", "target": "1000"})

    goals = client.get("/api/goals").json()

    assert goals["goals"][0] == {
        "category": "Meta: Casa",
        "name": "Apartamento",
        "target": "1000.00",
        "initial": "0.00",
        "saved": "50.00",
        "monthly": None,
        "remaining": "950.00",
        "percent": 5,
        "months_left": None,
    }
    assert goals["total"] == "50.00"


def goal(client: TestClient, name: str) -> dict[str, Any]:
    [found] = [g for g in client.get("/api/goals").json()["goals"] if g["name"] == name]
    return found


def test_goals_can_be_created_renamed_and_deleted(client: TestClient) -> None:
    data = {"name": "Carro/Moto", "target": "100", "initial": "40"}
    assert client.post("/api/goals", json=data).status_code == 201
    assert client.post("/api/goals", json=data).status_code == 409
    category = goal(client, "Carro/Moto")["category"]
    saving = {"kind": "contribution", "category": category, "payment_method": None}
    client.post("/api/entries", json=payload(**saving, amount="60", settled=True))
    url = f"/api/goals/{category}"

    assert client.put(url, json=data | {"name": "Casa"}).status_code == 409
    assert client.put(url, json=data | {"name": "Moto"}).status_code == 204
    assert goal(client, "Moto")["saved"] == "100.00"
    assert month(client)["movements"][0]["category"] == "Moto"
    assert client.get("/api/goals").json()["completed"] == 1

    assert client.delete(url).status_code == 204
    assert client.delete(url).status_code == 404
    goals = client.get("/api/goals").json()
    assert (goals["without_goal"], goals["total"]) == ("60.00", "60.00")
    assert client.post("/api/entries", json=payload(**saving)).status_code == 422


def test_goals_up_to_a_month(client: TestClient) -> None:
    saving = {"kind": "contribution", "category": "Meta: Casa", "payment_method": None}
    client.post("/api/entries", json=payload(**saving, settled=True))
    assert client.get("/api/goals?month=2026-12").json()["total"] == "0.00"
    assert client.get("/api/goals?month=2027-01").json()["total"] == "0.10"


def save_money(client: TestClient, amount: str, **changes: Any) -> dict[str, Any]:
    data = {"kind": "contribution", "category": "Meta: Casa", "amount": amount, "settled": True}
    data = payload(**(data | {"payment_method": None} | changes))
    response = client.post("/api/entries", json=data)
    assert response.status_code == 201, response.text
    return data


def test_goal_forecast_rounds_up(client: TestClient) -> None:
    url = "/api/goals/Meta: Casa"
    data = {"name": "Casa", "initial": "200", "monthly": "200"}
    for target, months in (("2000", 9), ("2001", 10), ("200", 0), (None, None)):
        assert client.put(url, json=data | {"target": target}).status_code == 204
        assert goal(client, "Casa")["months_left"] == months

    client.put(url, json=data | {"target": "2000", "monthly": None})
    found = goal(client, "Casa")
    assert (found["monthly"], found["months_left"]) == (None, None)
    assert (found["remaining"], found["percent"]) == ("1800.00", 10)


@pytest.mark.parametrize("monthly", ["0", "-1", "1.234"])
def test_invalid_monthly_amount_is_refused(client: TestClient, monthly: str) -> None:
    data = {"name": "Carro", "target": "100", "monthly": monthly}
    assert client.post("/api/goals", json=data).status_code == 422


def test_goal_without_the_monthly_field_keeps_it(client: TestClient) -> None:
    """The dialog of the current site does not know the field."""
    data = {"name": "Carro", "target": "100"}
    assert client.post("/api/goals", json=data | {"monthly": "30"}).status_code == 201
    client.put("/api/goals/Meta: Carro", json=data | {"target": "90"})

    found = goal(client, "Carro")
    assert (found["target"], found["monthly"], found["months_left"]) == ("90.00", "30.00", 3)


def test_saved_money_tells_where_it_came_from_and_where_it_is(client: TestClient) -> None:
    client.put("/api/goals/Meta: Casa", json={"name": "Apê", "target": None, "initial": "7"})
    salary = save_money(client, "200", saved_from="Conta do Itaú", payment_method="Nubank", day=10)
    cash = save_money(client, "50", category="Guardado sem meta", payment_method="Dinheiro", day=12)
    save_money(client, "999", settled=False)

    goals = client.get("/api/goals").json()

    assert goals["history"] == [
        {
            "entry_id": cash["id"],
            "date": "2027-01-12",
            "goal": None,
            "saved_from": None,
            "account": "Dinheiro",
            "amount": "50.00",
        },
        {
            "entry_id": salary["id"],
            "date": "2027-01-10",
            "goal": "Apê",
            "saved_from": "Conta do Itaú",
            "account": "Nubank",
            "amount": "200.00",
        },
    ]
    assert goals["accounts"] == [
        {"account": "Nubank", "total": "200.00"},
        {"account": "Dinheiro", "total": "50.00"},
        {"account": None, "total": "7.00"},
    ]
    assert goals["total"] == "257.00"
    before = client.get("/api/goals?month=2026-12").json()
    assert (before["history"], before["total"]) == ([], "7.00")


def test_accumulated_money_is_saved_without_leaving_the_month(
    client: TestClient, db: Session
) -> None:
    save_money(client, "300", kind="opening_balance", payment_method="Nubank")
    save_money(client, "40", saved_from="Conta do Itaú", payment_method="Nubank")

    goals = client.get("/api/goals").json()
    assert {item["amount"]: item["saved_from"] for item in goals["history"]} == {
        "300.00": "Dinheiro acumulado",
        "40.00": "Conta do Itaú",
    }
    assert goals["accounts"] == [{"account": "Nubank", "total": "340.00"}]

    january = date(2027, 1, 1)
    entries, settled = repository.load_entries(db), repository.load_settled(db)
    assert money_timeline(entries, settled, january, january)[january].saved == 40


def test_investments_appear_without_a_goal(client: TestClient, db: Session) -> None:
    db.merge(InvestmentConfig(id=1, initial_balance=20))
    db.commit()
    for kind, amount, start in (("investment", "300", "2027-01"), ("redemption", "100", "2027-02")):
        save_money(client, amount, kind=kind, category="Investimentos", start_month=start)

    def values(path: str) -> tuple[str, str]:
        goals = client.get(path).json()
        assert goals["accounts"] == [{"account": None, "total": goals["total"]}]
        return goals["without_goal"], goals["total"]

    assert values("/api/goals") == ("220.00", "220.00")
    assert values("/api/goals?month=2027-01") == ("320.00", "320.00")


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"kind": "income", "category": "Salário"},
        {"kind": "opening_balance", "category": "Meta: Casa"},
        {"kind": "investment", "category": "Investimentos"},
    ],
)
def test_saved_from_is_refused_in_expenses(client: TestClient, changes: dict[str, Any]) -> None:
    data = payload(**changes)
    response = client.post("/api/entries", json=data | {"saved_from": "Conta do Itaú"})
    assert response.status_code == 422
    assert "Só aportes" in response.json()["detail"][0]["msg"]
    assert client.post("/api/entries", json=data).status_code == 201


@pytest.mark.parametrize("saved_from", [" ", "x" * 81, "Dinheiro acumulado"])
def test_invalid_saved_from_is_refused(client: TestClient, saved_from: str) -> None:
    data = payload(kind="contribution", category="Meta: Casa", saved_from=saved_from)
    assert client.post("/api/entries", json=data).status_code == 422


def test_editing_without_the_origin_keeps_it(client: TestClient) -> None:
    """The form of the current site does not know the field."""
    data = save_money(client, "10", saved_from="Conta do Itaú")
    url = f"/api/entries/{data['id']}"
    old_form = {key: value for key, value in data.items() if key != "saved_from"}

    assert client.put(url, json=old_form | {"amount": "20"}).json()["saved_from"] == "Conta do Itaú"
    assert client.put(url, json=data | {"saved_from": None}).json()["saved_from"] is None
    client.put(url, json=data)
    changed = client.put(url, json=old_form | {"kind": "opening_balance"})
    assert changed.json()["saved_from"] is None


def test_refund_is_confirmed_apart_from_the_payment(client: TestClient) -> None:
    data = payload(person="Edu", settled=True)
    client.post("/api/entries", json=data)
    url = f"/api/entries/{data['id']}/reimbursements/2027-01"

    for received in (True, True, False, True):
        assert client.put(url, json={"settled": received}).status_code == 204
        result = month(client)
        [refund] = result["receivables"]
        assert (refund["person"], refund["amount"]) == ("Edu", "0.10")
        assert refund["received"] is received
        assert result["movements"][0]["settled"] is True

    # Without a person there is nothing to refund, even if the person comes back.
    for person in (None, "Edu"):
        client.put(f"/api/entries/{data['id']}", json=data | {"person": person})
    [refund] = month(client)["receivables"]
    assert refund["received"] is False


def test_only_other_peoples_purchases_are_refunded(client: TestClient) -> None:
    data = payload(reimbursed=True)
    client.post("/api/entries", json=data)
    url = f"/api/entries/{data['id']}/reimbursements"
    assert client.put(f"{url}/2027-01", json={"settled": True}).status_code == 422


def test_standard_voucher_credit_follows_the_configuration(client: TestClient) -> None:
    config = {
        "start_month": "2027-01",
        "opening_balance": "0",
        "monthly_credit": "100",
        "credit_day": 23,
    }
    client.put("/api/voucher", json=config)
    client.put("/api/voucher/2027-01", json={"amount": "100", "received": True})
    client.put("/api/voucher/2027-02", json={"amount": "70", "received": True})
    client.put("/api/voucher", json=config | {"monthly_credit": "120"})
    assert month(client, "2027-02")["vale"]["carried"] == "120.00"
    assert month(client, "2027-02")["vale"]["credit"] == "70.00"


def test_adding_the_same_card_twice_keeps_one(client: TestClient) -> None:
    data = new_card()
    first, second = (client.post("/api/cards", json=data) for _ in range(2))
    assert (first.status_code, second.status_code) == (201, 201)
    assert first.json() == second.json()

    with ThreadPoolExecutor() as pool:
        list(
            pool.map(
                lambda _: client.post("/api/cards", json=new_card("Casa", id=data["id"])), "abc"
            )
        )
    assert [c["payment_method"] for c in client.get("/api/cards").json()] == ["Viagens"]

    # Another card with the same name is not the same card.
    assert client.post("/api/cards", json=new_card()).json()["payment_method"] == "Viagens 2"


def test_simultaneous_cards_do_not_conflict(client: TestClient) -> None:
    with ThreadPoolExecutor() as pool:
        answers = list(pool.map(lambda _: client.post("/api/cards", json=new_card()), range(4)))
    assert sorted(a.json()["payment_method"] for a in answers) == [
        "Viagens",
        "Viagens 2",
        "Viagens 3",
        "Viagens 4",
    ]


def test_renaming_a_card_keeps_its_purchases(client: TestClient) -> None:
    client.post("/api/cards", json=new_card())
    data = payload(payment_method="Viagens", occurred_on="2027-01-05")
    client.post("/api/entries", json=data)
    before = month(client)["movements"]

    change = {k: v for k, v in new_card("Férias", closing_day=1, due_day=2).items() if k != "id"}
    assert client.put("/api/cards/Viagens", json=change).status_code == 204

    [card] = client.get("/api/cards").json()
    assert (card["payment_method"], card["name"]) == ("Viagens", "Férias")
    assert [e["id"] for e in client.get("/api/cards/Viagens/entries").json()] == [data["id"]]
    # The new dates are only for new purchases.
    assert month(client)["movements"] == before


def test_inactive_card_keeps_its_history_and_can_return(client: TestClient, db: Session) -> None:
    client.post("/api/cards", json=new_card())
    bought = payload(payment_method="Viagens")
    client.post("/api/entries", json=bought)
    client.post("/api/entries", json=payload())
    income = payload(kind="income", category="Salário", payment_method="Viagens")
    client.post("/api/entries", json=income)
    url = "/api/cards/Viagens/active"

    def since() -> str | None:
        return client.get("/api/cards").json()[0]["inactive_since"]

    assert client.put(url, json={"active": False}).status_code == 204
    assert since() == local_today().isoformat()
    db.execute(update(Card).values(inactive_since=date(2026, 5, 4)))
    db.commit()
    client.put(url, json={"active": False})
    assert since() == "2026-05-04"

    [entry] = client.get("/api/cards/Viagens/entries").json()
    assert entry == client.get(f"/api/entries/{bought['id']}").json()
    assert "Viagens" not in client.get("/api/options").json()["payment_methods"]

    for _ in range(2):
        assert client.put(url, json={"active": True}).status_code == 204
        assert since() is None
    assert client.get("/api/options").json()["payment_methods"][-1] == "Viagens"


def test_paying_an_invoice_is_idempotent_and_reversible(client: TestClient, db: Session) -> None:
    client.post("/api/cards", json=new_card())
    url = "/api/invoices/Viagens/2027-01"
    key, today = ("Viagens", date(2027, 1, 1)), local_today()

    def payments() -> dict[tuple[str, date], date]:
        db.rollback()
        return repository.load_invoice_payments(db)

    assert client.put(url, json={"paid": True}).status_code == 204
    assert payments() == {key: today}
    db.execute(update(InvoicePayment).values(paid_on=today - timedelta(3)))
    db.commit()
    client.put(url, json={"paid": True})
    assert payments() == {key: today - timedelta(3)}

    for _ in range(2):
        assert client.put(url, json={"paid": False}).status_code == 204
        assert payments() == {}
    client.put(url, json={"paid": True})
    assert payments() == {key: today}


def test_invoice_paid_on_an_unknown_day(client: TestClient, db: Session) -> None:
    client.post("/api/cards", json=new_card())
    db.add(InvoicePayment(payment_method="Viagens", month=date(2027, 1, 1), paid_on=None))
    db.commit()

    client.put("/api/invoices/Viagens/2027-01", json={"paid": True})

    assert list(repository.load_invoice_payments(db).values()) == [UNKNOWN_DAY]


@pytest.mark.parametrize("method", ["Inventado", "pix", "", "a\x00b", "x" * 31])
def test_unknown_payment_method_is_refused(client: TestClient, method: str) -> None:
    data = payload()
    client.post("/api/entries", json=data)

    new = client.post("/api/entries", json=payload(payment_method=method))
    change = client.put(f"/api/entries/{data['id']}", json=data | {"payment_method": method})

    assert (new.status_code, change.status_code) == (422, 422)
    if len(method) <= 30:
        assert new.json()["detail"] == "Esta forma de pagamento não existe."
    assert [e["payment_method"] for e in client.get("/api/entries").json()] == ["Pix"]


def test_purchase_on_a_new_card_is_accepted(client: TestClient) -> None:
    client.post("/api/cards", json=new_card())
    data = payload(payment_method="Viagens", kind="installment", total_months=2)

    assert client.post("/api/entries", json=data).json()["payment_method"] == "Viagens"

    result = month(client, "2027-02")
    assert result["movements"][0]["payment_method"] == "Viagens"
    # Without the day of the purchase, only its invoice is known.
    assert result["movements"][0]["occurred_on"] is None


def test_confirmations_keep_the_first_day(client: TestClient, db: Session) -> None:
    data = payload(person="Edu")
    client.post("/api/entries", json=data)
    for path, table in (("settlements", Settlement), ("reimbursements", Reimbursement)):
        url = f"/api/entries/{data['id']}/{path}/2027-01"
        client.put(url, json={"settled": True})
        assert db.scalars(select(table.settled_on)).one() == local_today()
        db.execute(update(table).values(settled_on=date(2026, 5, 4)))
        db.commit()
        client.put(url, json={"settled": True})
        assert db.scalars(select(table.settled_on)).one() == date(2026, 5, 4)
        db.commit()


def test_entry_created_as_paid_does_not_invent_the_day(client: TestClient, db: Session) -> None:
    client.post("/api/entries", json=payload(settled=True))
    assert db.scalars(select(Settlement.settled_on)).one() is None


# What the new site sends


def purchase(**changes: Any) -> dict[str, Any]:
    return {
        "id": str(uuid4()),
        "kind": "single",
        "description": "Tênis",
        "category": "Outras",
        "payment_method": "Viagens",
        "amount": "90",
        "occurred_on": "2026-10-11",
    } | changes


@pytest.mark.parametrize(
    ("changes", "start", "day", "occurred_on"),
    [
        ({}, "2026-10", 20, "2026-10-11"),
        # A purchase on the closing day is already in the next invoice.
        ({"occurred_on": "2026-10-12"}, "2026-11", 20, "2026-10-12"),
        ({"occurred_on": "2026-12-12"}, "2027-01", 20, "2026-12-12"),
        ({"kind": "fixed"}, "2026-10", 20, "2026-10-11"),
        ({"payment_method": "Pix"}, "2026-10", 11, "2026-10-11"),
        ({"payment_method": "Alelo"}, "2026-10", 11, "2026-10-11"),
        # Every month has its own date, so this one is only the first.
        ({"payment_method": "Pix", "kind": "fixed"}, "2026-10", 11, None),
    ],
)
def test_server_decides_the_invoice_of_a_card_purchase(
    client: TestClient,
    october_18: None,
    changes: dict[str, Any],
    start: str,
    day: int,
    occurred_on: str | None,
) -> None:
    client.post("/api/cards", json=new_card())
    response = client.post("/api/expenses", json=purchase(**changes))
    assert response.status_code == 201, response.text
    entry = response.json()
    assert (entry["start_month"], entry["day"]) == (start, day)
    assert (entry["occurred_on"], entry["settled_count"]) == (occurred_on, 0)


def test_partly_paid_purchase_across_the_year(client: TestClient, october_18: None) -> None:
    client.post("/api/cards", json=new_card())
    data = purchase(kind="installment", occurred_on="2026-10-12", total_months=5, paid_before=2)

    entry = client.post("/api/expenses", json=data).json()

    # The first invoice was November's, so the third installment is in January's.
    assert (entry["start_month"], entry["last_month"]) == ("2027-01", "2027-03")
    counted = {
        value: [(m["installment"], m["settle_month"]) for m in month(client, value)["movements"]]
        for value in ("2026-11", "2026-12", "2027-01", "2027-02", "2027-03")
    }
    assert counted == {
        "2026-11": [],
        "2026-12": [(3, "2027-01")],
        "2027-01": [(4, "2027-02")],
        "2027-02": [(5, "2027-03")],
        "2027-03": [],
    }


def test_partly_paid_purchase_without_a_card(client: TestClient, october_18: None) -> None:
    data = purchase(kind="installment", payment_method="Boleto", total_months=4, paid_before=3)
    entry = client.post("/api/expenses", json=data).json()
    assert (entry["start_month"], entry["last_month"], entry["day"]) == ("2027-01", "2027-01", 11)


def test_card_needs_its_dates(client: TestClient, october_18: None) -> None:
    client.post("/api/cards", json=new_card(closing_day=None, due_day=None))
    for method in ("Viagens", "Itaú"):
        response = client.post("/api/expenses", json=purchase(payment_method=method))
        assert response.status_code == 422
        assert response.json()["detail"] == (
            "Informe o fechamento e o vencimento deste cartão antes de lançar."
        )
    response = client.post("/api/expenses", json=purchase(payment_method="Inventado"))
    assert response.json()["detail"] == "Esta forma de pagamento não existe."
    assert client.get("/api/entries").json() == []


def test_sending_the_same_expense_twice_keeps_one(client: TestClient, october_18: None) -> None:
    client.post("/api/cards", json=new_card())
    data = purchase()
    first = client.post("/api/expenses", json=data)
    with ThreadPoolExecutor() as pool:
        again = list(pool.map(lambda _: client.post("/api/expenses", json=data), range(4)))

    assert {answer.status_code for answer in again} == {201}
    assert all(answer.json() == first.json() for answer in again)
    assert len(client.get("/api/entries").json()) == 1


def test_late_retry_does_not_undo_an_edit(client: TestClient, october_18: None) -> None:
    client.post("/api/cards", json=new_card())
    data = purchase()
    entry = client.post("/api/expenses", json=data).json()
    edited = {k: v for k, v in entry.items() if k not in ("id", "last_month", "settled_count")}
    client.put(f"/api/entries/{data['id']}", json=edited | {"amount": "75"})
    # Not even when the card can no longer take purchases.
    dates = {k: v for k, v in new_card(closing_day=None, due_day=None).items() if k != "id"}
    assert client.put("/api/cards/Viagens", json=dates).status_code == 204

    response = client.post("/api/expenses", json=data)

    assert (response.status_code, response.json()["amount"]) == (201, "75.00")
    assert [e["amount"] for e in client.get("/api/entries").json()] == ["75.00"]


def edit(client: TestClient, data: dict[str, Any], **changes: Any) -> Any:
    body = {k: v for k, v in (data | changes).items() if k != "id"}
    return client.put(f"/api/expenses/{data['id']}", json=body)


@pytest.mark.parametrize(
    ("changes", "start", "day"),
    [
        ({"amount": "75", "description": "Sapato"}, "2026-10", 20),
        ({"occurred_on": "2026-10-12"}, "2026-11", 20),
        ({"payment_method": "Pix"}, "2026-10", 11),
        ({"kind": "installment", "total_months": 3, "paid_before": 1}, "2026-11", 20),
    ],
)
def test_editing_an_expense_finds_its_invoice_again(
    client: TestClient, october_18: None, changes: dict[str, Any], start: str, day: int
) -> None:
    client.post("/api/cards", json=new_card())
    data = purchase()
    client.post("/api/expenses", json=data)

    for _ in range(2):
        response = edit(client, data, **changes)
        assert response.status_code == 200, response.text
        entry = response.json()
        assert (entry["start_month"], entry["day"]) == (start, day)


def test_editing_only_the_amount_keeps_the_invoice_of_before(
    client: TestClient, october_18: None
) -> None:
    client.post("/api/cards", json=new_card())
    data = purchase()
    client.post("/api/expenses", json=data)
    dates = {k: v for k, v in new_card(closing_day=5, due_day=9).items() if k != "id"}
    client.put("/api/cards/Viagens", json=dates)

    entry = edit(client, data, amount="75").json()

    assert (entry["start_month"], entry["day"], entry["amount"]) == ("2026-10", 20, "75.00")


def test_unknown_day_of_a_purchase_stays_unknown(client: TestClient, october_18: None) -> None:
    client.post("/api/cards", json=new_card())
    old = payload(payment_method="Viagens", start_month="2026-09", day=20)
    client.post("/api/entries", json=old)
    data = purchase(id=old["id"], occurred_on=None)

    entry = edit(client, data).json()
    assert (entry["start_month"], entry["day"], entry["occurred_on"]) == ("2026-09", 20, None)

    refused = edit(client, data, payment_method="Pix")
    assert (refused.status_code, refused.json()["detail"]) == (422, "Escreva quando foi a compra.")


def test_only_expenses_are_edited_as_expenses(client: TestClient, october_18: None) -> None:
    income = payload(kind="income", category="Outras", payment_method=None)
    client.post("/api/entries", json=income)
    assert edit(client, purchase(id=income["id"])).status_code == 422
    assert edit(client, purchase()).status_code == 404


@pytest.mark.parametrize(
    ("occurred_on", "accepted"),
    [
        ("2021-10-17", False),
        ("2021-10-18", True),
        ("2027-10-18", True),
        ("2027-10-19", False),
    ],
)
def test_expense_far_from_today_is_refused(
    client: TestClient, october_18: None, occurred_on: str, accepted: bool
) -> None:
    client.post("/api/cards", json=new_card())
    response = client.post("/api/expenses", json=purchase(occurred_on=occurred_on))
    assert response.status_code == (201 if accepted else 422)
    if not accepted:
        assert "Confira a data" in response.json()["detail"]
    # Only this form is so strict: other ones may register what is old.
    old = payload(payment_method="Viagens", occurred_on=occurred_on)
    assert client.post("/api/entries", json=old).status_code == 201


@pytest.mark.parametrize(
    "changes",
    [
        {"kind": "income", "category": "Outras"},
        {"kind": "installment"},
        {"kind": "installment", "total_months": 3, "paid_before": 3},
        {"paid_before": 1},
        {"total_months": 3},
        {"category": "Salário"},
        {"payment_method": None},
        {"amount": "0"},
        {"occurred_on": None},
        {"person": "\x00"},
        {"description": "a\x00b"},
    ],
)
def test_invalid_expenses_are_rejected(
    client: TestClient, october_18: None, changes: dict[str, Any]
) -> None:
    client.post("/api/cards", json=new_card())
    assert client.post("/api/expenses", json=purchase(**changes)).status_code == 422
    assert client.get("/api/entries").json() == []


def test_new_routes_require_login(anonymous: TestClient) -> None:
    assert anonymous.post("/api/expenses", json=purchase()).status_code == 401
    assert anonymous.put("/api/limits", json={"limits": {}}).status_code == 401


def test_limits_are_saved_together_or_not_at_all(client: TestClient) -> None:
    def limits() -> dict[str, str]:
        found = month(client)["spending"]
        return {s["category"]: s["limit"] for s in found if s["limit"] is not None}

    def save(**values: str | None) -> int:
        return client.put("/api/limits", json={"limits": values}).status_code

    assert save(Casa="1300", Lazer="300") == 204
    assert limits() == {"Casa": "1300.00", "Lazer": "300.00"}

    for wrong in ({"Salário": "5"}, {"Mercado": "0"}, {"Mercado": "1.234"}, {"Inventada": "1"}):
        assert save(Casa="1", Lazer=None, **wrong) == 422
        assert limits() == {"Casa": "1300.00", "Lazer": "300.00"}

    for _ in range(2):
        # What is left out stays as it was.
        assert save(Lazer=None, Pets="250") == 204
        assert limits() == {"Casa": "1300.00", "Pets": "250.00"}


def test_income_enters_in_the_month_of_its_day(client: TestClient, db: Session) -> None:
    data = payload(kind="income", category="Outras", occurred_on="2027-02-10")
    response = client.post("/api/entries", json=data)
    assert response.status_code == 422
    assert response.json()["detail"] == (
        "A data da receita precisa ser do mesmo mês em que ela entra."
    )
    assert client.post("/api/entries", json=data | {"start_month": "2027-02"}).status_code == 201
    url = f"/api/entries/{data['id']}"
    assert client.put(url, json=data).status_code == 422

    # One that was saved like this before can still be edited.
    db.execute(update(Entry).values(start_month=date(2027, 1, 1)))
    db.commit()
    assert client.put(url, json=data | {"amount": "5"}).json()["amount"] == "5.00"
    assert client.put(url, json=data | {"occurred_on": "2027-03-10"}).status_code == 422


@pytest.mark.parametrize("name", ["a\x00b", "a\nb", "a\x7fb", "\ta\x85b\n"])
def test_control_characters_become_spaces(client: TestClient, name: str) -> None:
    assert client.post("/api/cards", json=new_card(name, bank=name)).status_code == 201
    assert client.post("/api/goals", json={"name": name, "target": None}).status_code == 201
    add(client, person=name)
    add(client, kind="contribution", category="Meta: a b", payment_method=None, saved_from=name)

    [card] = client.get("/api/cards").json()
    assert (card["payment_method"], card["name"], card["bank"]) == ("a b", "a b", "a b")
    assert "a b" in [goal["name"] for goal in client.get("/api/goals").json()["goals"]]
    entries = client.get("/api/entries").json()
    assert {entry["person"] for entry in entries} == {"a b", None}
    assert {entry["saved_from"] for entry in entries} == {"a b", None}


@pytest.mark.parametrize("name", ["", " ", "\x00", "\t\n"])
def test_blank_texts_are_refused(client: TestClient, name: str) -> None:
    assert client.post("/api/cards", json=new_card(name)).status_code == 422
    assert client.post("/api/cards", json=new_card(bank=name)).status_code == 422
    assert client.post("/api/goals", json={"name": name, "target": None}).status_code == 422
    assert client.post("/api/entries", json=payload(person=name)).status_code == 422


def test_card_key_with_a_control_character_is_not_found(client: TestClient) -> None:
    client.post("/api/cards", json=new_card())
    for key in ("a%00b", "a%0Ab"):
        assert client.get(f"/api/cards/{key}/entries").status_code == 404
        assert client.put(f"/api/cards/{key}/active", json={"active": True}).status_code == 404
        assert client.put(f"/api/invoices/{key}/2027-01", json={"paid": True}).status_code == 404


def test_options_leave_out_every_inactive_card(client: TestClient) -> None:
    for name in ("Nubank", "Itaú", "Viagens"):
        client.post("/api/cards", json=new_card(name))
    for name in ("Nubank", "Viagens"):
        client.put(f"/api/cards/{name}/active", json={"active": False})

    methods = client.get("/api/options").json()["payment_methods"]
    assert "Nubank" not in methods and "Viagens" not in methods
    # A known card without a row was never made inactive.
    assert {"Itaú", "Mercado Pago", "Pix"} <= set(methods)

    client.put("/api/cards/Nubank/active", json={"active": True})
    assert "Nubank" in client.get("/api/options").json()["payment_methods"]


def store_old_texts(client: TestClient, db: Session) -> None:
    """Saved before control characters became spaces."""
    add_card(client, "Viagens", 12, 20)
    db.execute(update(Card).values(name="Via\tgens", bank="Banco\tAzul"))
    for person in ("Ana\tPaula", "Ana\nPaula"):
        data = payload(person="x", payment_method="Viagens")
        assert client.post("/api/entries", json=data).status_code == 201
        db.execute(update(Entry).where(Entry.person == "x").values(person=person))
    db.add(Goal(category="Meta: a\tb", name="a\tb"))
    db.commit()
    data = payload(kind="contribution", category="Meta: a\tb", saved_from="x")
    assert client.post("/api/entries", json=data).status_code == 201
    db.execute(update(Entry).where(Entry.saved_from == "x").values(saved_from="Conta\tAzul"))
    db.commit()


def test_old_texts_with_control_characters_are_still_read(client: TestClient, db: Session) -> None:
    store_old_texts(client, db)
    people = {"Ana\tPaula", "Ana\nPaula"}

    for path in ("entries", "cards/Viagens/entries"):
        entries = client.get(f"/api/{path}").json()
        assert {entry["person"] for entry in entries} - {None} == people
    for entry in client.get("/api/entries").json():
        assert client.get(f"/api/entries/{entry['id']}").json() == entry
    [card] = client.get("/api/cards").json()
    assert (card["name"], card["bank"]) == ("Via\tgens", "Banco\tAzul")
    assert {r["person"] for r in month(client)["receivables"]} == people
    assert set(client.get("/api/options").json()["people"]) == people


def test_old_texts_can_be_saved_again(client: TestClient, db: Session) -> None:
    store_old_texts(client, db)
    add(client, kind="fixed", person="x", start_month="2026-10")
    db.execute(update(Entry).where(Entry.person == "x").values(person="Edu\tLima"))
    db.commit()

    for entry in client.get("/api/entries").json():
        # "Encerrar em" sends the whole entry with a number of months.
        change = {"total_months": 3} if entry["kind"] == "fixed" else {"amount": "7.00"}
        response = client.put(f"/api/entries/{entry['id']}", json=entry | change)
        assert response.status_code == 200, response.text
        cleaned = {
            name: entry[name] and entry[name].replace("\t", " ").replace("\n", " ")
            for name in ("person", "saved_from")
        }
        saved = client.get(f"/api/entries/{entry['id']}").json()
        assert {name: saved[name] for name in (*cleaned, *change)} == cleaned | change
    [card] = client.get("/api/cards").json()
    assert client.put("/api/cards/Viagens", json=card).status_code in (200, 204)
    assert client.get("/api/cards").json()[0]["bank"] == "Banco Azul"


@pytest.mark.parametrize("replace", [False, True])
def test_old_texts_survive_our_own_backup(client: TestClient, db: Session, replace: bool) -> None:
    store_old_texts(client, db)
    exported = client.get("/api/backup")
    assert exported.status_code == 200
    assert exported.json()["cards"][0]["bank"] == "Banco\tAzul"

    params = {"dry_run": False, "replace": replace}
    response = client.post("/api/backup", params=params, content=exported.content)

    assert response.status_code == 200, response.text
    assert response.json()["warnings"] == []
    entries = client.get("/api/entries").json()
    assert [e["person"] for e in entries if e["person"]] == ["Ana Paula"] * 2
    assert [e["saved_from"] for e in entries if e["saved_from"]] == ["Conta Azul"]
    assert [g["name"] for g in client.get("/api/goals").json()["goals"]].count("a b") == 1
    [card] = client.get("/api/cards").json()
    assert (card["name"], card["bank"]) == ("Via gens", "Banco Azul")


def test_simultaneous_limits_do_not_conflict(client: TestClient, db: Session) -> None:
    names = ["Casa", "Mercado", "Transporte", "Lazer", "Pets", "Saúde", "Educação", "Outras"]

    def save(number: int) -> int:
        order = names if number % 2 else names[::-1]
        limits = dict.fromkeys(order, str(number + 1))
        return client.put("/api/limits", json={"limits": limits}).status_code

    def save_one(number: int) -> int:
        return client.put("/api/limits/Casa", json={"amount": str(number + 1)}).status_code

    for request in (save, save_one):
        for _ in range(5):
            db.execute(delete(CategoryLimit))
            db.commit()
            with ThreadPoolExecutor(8) as pool:
                assert set(pool.map(request, range(8))) == {204}
            limits = {s["limit"] for s in month(client)["spending"]} - {None}
            assert len(limits) == 1  # Everything from the same request.


def test_goal_key_with_a_nul_is_an_unknown_goal(client: TestClient) -> None:
    saving = {"kind": "contribution", "payment_method": None}
    for category in ("Meta: a\x00b", "Meta: Inexistente"):
        response = client.post("/api/entries", json=payload(**saving, category=category))
        assert response.status_code == 422
        assert response.json()["detail"] == "Esta meta não existe mais."
    for path in ("Meta: a%00b", "Meta: Inexistente"):
        answers = (
            client.delete(f"/api/goals/{path}"),
            client.put(f"/api/goals/{path}", json={"name": "X", "target": None}),
        )
        for response in answers:
            assert (response.status_code, response.json()["detail"]) == (
                404,
                "Meta não encontrada.",
            )
