import os
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from app.domain.enums import EXPENSE_KINDS
from app.domain.invoices import invoice_dates
from app.domain.months import add_months, parse_month
from tools.demo import record_demo
from tools.demo_data import CARDS, TODAY
from tools.scratch_database import scratch_database

OCTOBER = "months/2026-10"


@pytest.fixture(scope="module")
def recorded() -> Iterator[dict[str, Any]]:
    """Recorded once, in a database of its own. The tests only read it."""
    with scratch_database(f"_demo_test{os.environ.get('TEST_DB_SUFFIX', '')}") as engine:
        yield record_demo(engine)


def test_october_matches_the_design(recorded: dict[str, Any]) -> None:
    month = recorded[OCTOBER]
    money = month["money"]
    assert [money[k] for k in ("carried", "salary", "extra", "saved", "spent", "balance")] == [
        "420.00",
        "3800.00",
        "300.00",
        "200.00",
        "2860.00",
        "1460.00",
    ]
    assert {c["category"]: c["spent"] for c in month["spending"] if c["spent"] != "0.00"} == {
        "Casa": "1210.00",
        "Mercado": "540.00",
        "Transporte": "390.00",
        "Lazer": "310.00",
        "Pets": "230.00",
        "Saúde": "180.00",
    }
    assert {i["card"]: (i["total"], i["status"]) for i in month["invoices"]} == {
        "Itaú": ("640.00", "open"),
        "Mercado Pago": ("380.00", "closed"),
        "Nubank": ("520.00", "paid"),
    }
    assert month["vale"]["balance"] == "412.00"
    assert [m["amount"] for m in month["upcoming_installments"]] == ["430.00", "310.00", "180.00"]


def test_home_matches_the_design(recorded: dict[str, Any]) -> None:
    month = recorded[OCTOBER]

    assert month["today"] == TODAY.isoformat() == "2026-10-18"
    assert month["money"]["mood"] == "calm"
    assert [(k["kind"], k["total"], k["count"]) for k in month["kinds"]][1:] == [
        ("installment", "520.00", 4),
        ("single", "860.00", 23),
    ]
    assert month["kinds"][0]["total"] == "1480.00"
    assert [
        (s["description"], s["due_date"], s["amount"], s["received"]) for s in month["salaries"]
    ] == [
        ("Salário do Caio", "2026-10-05", "3800.00", True),
        ("Salário da Ana", "2026-10-20", "2400.00", False),
    ]
    assert [(r["kind"], r["category"], r["amount"], r["month"]) for r in month["remarks"]] == [
        ("over_limit", "Lazer", "10.00", None),
        ("per_day", None, "112.00", None),
        ("less_than_before", "Mercado", "70.00", "2026-09"),
    ]
    limits = {c["category"]: c["limit"] for c in month["spending"] if c["limit"]}
    assert limits == {
        "Casa": "1300.00",
        "Mercado": "700.00",
        "Transporte": "400.00",
        "Lazer": "300.00",
        "Pets": "250.00",
        "Saúde": "250.00",
    }


def test_the_last_days_match_the_list_of_the_design(recorded: dict[str, Any]) -> None:
    """In the order of the screen: the newest day first and, in a day, the newest entry."""
    movements = sorted(
        recorded[OCTOBER]["movements"],
        key=lambda m: (m["charged_on"], m["created_at"]),
        reverse=True,
    )
    # The screen leaves the voucher to its own tab, as it is not part of the money we have.
    shown = [
        (int(m["charged_on"][-2:]), m["description"], m["payment_method"], m["amount"])
        for m in movements
        if "2026-10-12" <= m["charged_on"] <= "2026-10-18" and m["payment_method"] != "Alelo"
    ]
    assert shown == [
        (18, "Feira da semana", "Pix", "62.00"),
        (18, "Farmácia", "Itaú", "48.00"),
        (17, "Cinema", "Débito", "74.00"),
        (17, "Ração", "Itaú", "130.00"),
        (17, "Presente da Marina", "Itaú", "120.00"),
        (15, "Supermercado", "Itaú", "215.00"),
        (15, "Gasolina", "Nubank", "150.00"),
        (12, "Trabalho extra", None, "300.00"),
    ]


def test_invoices_have_the_purchases_of_the_design(recorded: dict[str, Any]) -> None:
    invoices = {i["card"]: i for i in recorded[OCTOBER]["invoices"]}
    purchases = {
        card: {
            (e["description"], e["amount"], e["installment"], e["charged_on"])
            for e in invoice["entries"]
        }
        for card, invoice in invoices.items()
    }

    assert purchases == {
        "Itaú": {
            ("Supermercado", "215.00", None, "2026-10-15"),
            ("Ração", "130.00", 2, "2026-10-17"),
            ("Presente da Marina", "120.00", None, "2026-10-17"),
            ("Ferramentas do Pedro", "85.00", None, "2026-10-09"),
            ("Farmácia", "48.00", None, "2026-10-18"),
            ("Streaming", "42.00", None, "2026-10-10"),
        },
        "Mercado Pago": {
            ("Internet", "110.00", None, "2026-10-03"),
            ("Academia", "90.00", None, "2026-10-05"),
            # Screen 07 says October 10, but then Lazer would go over its R$ 310.
            ("Jantar fora", "180.00", None, "2026-09-26"),
        },
        "Nubank": {
            # Screen 08 says days 2, 2 and 6. Screens 02 and 03, which come first, have Gasolina on
            # day 15, a small dot on day 2 and none on day 6.
            ("Gasolina", "150.00", None, "2026-09-15"),
            ("Mercado da semana", "120.00", None, "2026-09-22"),
            ("Banho e tosa", "90.00", None, "2026-09-24"),
            ("Revisão do carro", "160.00", 1, "2026-10-01"),
        },
    }
    assert (invoices["Itaú"]["ours"], invoices["Itaú"]["others"]) == ("435.00", "205.00")
    assert invoices["Nubank"]["paid_on"] == "2026-10-14"


def test_receivables_and_bills_match_the_design(recorded: dict[str, Any]) -> None:
    month = recorded[OCTOBER]

    assert [(r["person"], r["amount"], r["received_on"]) for r in month["receivables"]] == [
        ("Pedro", "85.00", None),
        ("Marina", "120.00", None),
        ("Lucas", "60.00", "2026-10-10"),
    ]
    assert [(b["name"], b["amount"], b["late"], b["paid_on"]) for b in month["bills"]] == [
        ("Energia", "170.00", True, None),
        ("Mercado Pago", "380.00", False, None),
        ("Água", "80.00", False, None),
        ("Itaú", "640.00", False, None),
        ("Aluguel", "850.00", False, "2026-10-05"),
        ("Nubank", "520.00", False, "2026-10-14"),
    ]


def test_year_matches_the_design(recorded: dict[str, Any]) -> None:
    year = recorded["years/2026/overview"]

    assert {
        name: year[name]
        for name in ("carried", "received", "spent", "saved", "balance", "average", "receivable")
    } == {
        "carried": "150.00",
        "received": "34060.00",
        "spent": "31450.00",
        "saved": "1300.00",
        "balance": "1460.00",
        "average": "3145.00",
        "receivable": "205.00",
    }
    assert year["most_expensive"] == {"month": "2026-07", "amount": "3890.00"}
    assert year["cheapest"] == {"month": "2026-04", "amount": "2780.00"}
    assert year["installment_share"] == 19
    assert [(u["month"], u["free"], u["committed"]) for u in year["upcoming"]] == [
        ("2026-11", "4290.00", "1910.00"),
        ("2026-12", "4410.00", "1790.00"),
        ("2027-01", "4540.00", "1660.00"),
    ]
    # Received, fixed, installments, single, saved and what was left of each closed month.
    names = ("received", "fixed", "installments", "single", "saved", "balance")
    assert [[int(Decimal(m[name])) for name in names] for m in year["months"][:10]] == [
        [3240, 1480, 640, 1030, 0, 240],
        [3240, 1480, 590, 870, 200, 340],
        [3240, 1480, 720, 1220, 0, 160],
        [3240, 1480, 480, 820, 250, 370],
        [3240, 1480, 560, 1020, 150, 400],
        [3240, 1480, 610, 1220, 0, 330],
        [3740, 1480, 820, 1590, 0, 180],
        [3240, 1480, 550, 960, 250, 180],
        [3540, 1480, 610, 960, 250, 420],
        [4100, 1480, 520, 860, 200, 1460],
    ]
    assert [(c["category"], c["total"], c["percent"]) for c in year["categories"]] == [
        ("Casa", "13200.00", 42),
        ("Mercado", "6300.00", 20),
        ("Transporte", "4150.00", 13),
        ("Lazer", "3400.00", 11),
        ("Pets", "2400.00", 8),
        ("Saúde", "2000.00", 6),
    ]


def test_the_groups_of_the_year_are_close_to_the_design(recorded: dict[str, Any]) -> None:
    """The design forgot 138 of fixed expenses a month, so the last group has one more line."""
    groups = recorded["years/2026/overview"]["groups"]

    assert [(g["key"], g["until_today"]) for g in groups] == [
        ("income", "34060.00"),
        ("home", "12100.00"),
        ("other", "8800.00"),
    ]
    assert [{line["name"]: line["until_today"] for line in g["lines"]} for g in groups] == [
        {
            "Salário do Caio": "32960.00",
            "Salário da Ana": "0.00",
            "Dinheiro extra": "1100.00",
            "Vale-alimentação": "6000.00",
        },
        {"Aluguel": "8500.00", "Energia": "1700.00", "Internet": "1100.00", "Água": "800.00"},
        {
            "Parcelas": "6100.00",
            "Cesta de orgânicos": "1380.00",
            "Academia": "900.00",
            "Streaming": "420.00",
        },
    ]


def test_goals_match_the_design(recorded: dict[str, Any]) -> None:
    goals = recorded["goals"]

    assert goals == recorded["goals?month=2026-10"]
    assert goals["total"] == "8900.00"
    assert goals["without_goal"] == "300.00"
    assert {g["name"]: (g["saved"], g["target"], g["percent"]) for g in goals["goals"]} == {
        "Viagem de férias": ("3200.00", "5000.00", 64),
        "Reserva de emergência": ("4500.00", "10000.00", 45),
        "Notebook novo": ("900.00", "3000.00", 30),
    }
    assert next(g["months_left"] for g in goals["goals"] if g["name"] == "Viagem de férias") == 9
    assert {a["account"]: a["total"] for a in goals["accounts"]} == {
        "Nubank": "5200.00",
        "Mercado Pago": "2700.00",
        "Itaú": "1000.00",
    }
    columns = ("date", "goal", "saved_from", "account", "amount")
    assert [tuple(row[c] for c in columns) for row in goals["history"][:3]] == [
        ("2026-10-10", "Viagem de férias", "Conta do Itaú", "Nubank", "200.00"),
        ("2026-09-08", "Notebook novo", "Conta do Nubank", "Mercado Pago", "250.00"),
        ("2026-09-01", "Reserva de emergência", "Dinheiro acumulado", "Nubank", "4000.00"),
    ]


def test_vale_and_inactive_card_match_the_design(recorded: dict[str, Any]) -> None:
    vale = recorded[OCTOBER]["vale"]
    assert [vale[k] for k in ("carried", "credit", "spent")] == ["92.00", "600.00", "280.00"]

    inactive = [card for card in recorded["cards"] if card["inactive_since"]]
    assert [card["name"] for card in inactive] == ["Banco Exemplo"]
    assert inactive[0]["inactive_since"].startswith("2026-08")
    assert recorded["cards/Banco Exemplo/entries"]


def test_no_month_ends_in_the_red(recorded: dict[str, Any]) -> None:
    for month in recorded["years/2026/overview"]["months"]:
        assert Decimal(month["balance"]) >= 0, month["month"]
        assert Decimal(recorded[f"months/{month['month']}"]["vale"]["balance"]) >= 0


def test_only_the_past_is_confirmed(recorded: dict[str, Any]) -> None:
    unpaid = []
    for number in range(1, 13):
        for o in recorded[f"months/2026-{number:02}"]["movements"]:
            past = o["due_date"] <= TODAY.isoformat()
            assert past or not o["settled"], o
            if past and not o["settled"]:
                unpaid.append((o["description"], o["due_date"][:7]))

    assert unpaid == [("Energia", "2026-10")]


def test_every_path_the_site_reads_is_recorded(recorded: dict[str, Any]) -> None:
    assert {"me", "options", "entries", "cards", "voucher", "backup", "goals"} <= recorded.keys()
    for entry in recorded["entries"]:
        assert recorded[f"entries/{entry['id']}"] == entry
    for card in recorded["cards"]:
        assert f"cards/{card['payment_method']}/entries" in recorded
    for year in (2025, 2026, 2027):
        assert f"years/{year}/overview" in recorded
        for number in range(1, 13):
            month = f"{year}-{number:02}"
            assert {f"months/{month}", f"goals?month={month}"} <= recorded.keys()


def test_nothing_shows_when_it_was_recorded(recorded: dict[str, Any]) -> None:
    def days(value: Any) -> Iterator[str]:
        if isinstance(value, dict):
            yield from (v[:10] for k, v in value.items() if k in ("created_at", "createdAt"))
            value = list(value.values())
        if isinstance(value, list):
            for item in value:
                yield from days(item)

    assert set(days(recorded)) == {TODAY.isoformat()}


def test_card_purchases_are_in_the_right_invoice(recorded: dict[str, Any]) -> None:
    purchases = [
        e
        for e in recorded["entries"]
        if e["payment_method"] in CARDS and e["kind"] in EXPENSE_KINDS
    ]

    assert purchases
    for e in purchases:
        _, closing_day, due_day = CARDS[e["payment_method"]]
        bought = date.fromisoformat(e["occurred_on"])
        month = add_months(parse_month(e["start_month"]), -e["paid_before"])
        closes_on = invoice_dates(month, closing_day, due_day).closes_on
        opened_on = invoice_dates(add_months(month, -1), closing_day, due_day).closes_on
        assert opened_on <= bought < closes_on, e
        assert e["day"] == due_day


def test_the_notices_match_the_design(recorded: dict[str, Any]) -> None:
    notices = recorded["notices"]
    assert [(b["name"], b["due_on"], b["amount"], b["late"]) for b in notices["pending"]] == [
        # The screen says day 16, but the list of movements, which came first, has it on day 10.
        ("Energia", "2026-10-10", "170.00", True),
        ("Mercado Pago", "2026-10-22", "380.00", False),
    ]
    assert notices["remarks"] == recorded[OCTOBER]["remarks"]
    assert [(c["kind"], c["name"], c["amount"], c["date"]) for c in notices["changes"]] == [
        ("invoice_paid", "Nubank", "520.00", "2026-10-14"),
        ("saved", "Viagem de férias", "200.00", "2026-10-10"),
        ("salary_received", "Salário do Caio", "3800.00", "2026-10-05"),
    ]
