"""Records what the API answers about an invented year, for the public demo of the site.

uv run python -m tools.demo frontend/dist-demo/demo.json
"""

import argparse
import json
from collections.abc import Callable, Iterator
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote
from uuid import NAMESPACE_URL, uuid5

from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.clock import BRAZIL, local_today
from app.domain.months import format_month
from app.main import app
from app.persistence.database import get_db
from app.persistence.models import User
from app.web.auth import current_user
from tools.demo_data import (
    CARDS,
    ENTRIES,
    EXPENSES,
    GOALS,
    INACTIVE_CARDS,
    LATE,
    LIMITS,
    PERSON_NAME,
    REFUNDS,
    TODAY,
    UNUSED_GOAL,
    VOUCHER,
)
from tools.scratch_database import scratch_database

# The year with data and the ones around it, which the arrows of the pages lead to.
YEARS = range(TODAY.year - 1, TODAY.year + 2)
MONTHS = [f"{year}-{number:02}" for year in YEARS for number in range(1, 13)]


def _id(name: str | int) -> str:
    return str(uuid5(NAMESPACE_URL, f"pigbot-demo-{name}"))


# The database would use the real clock. In the recording, each entry is one second after another.
CREATED_AT = {
    _id(number): datetime(TODAY.year, TODAY.month, TODAY.day, tzinfo=BRAZIL)
    + timedelta(seconds=number)
    for number in range(len(ENTRIES) + len(EXPENSES))
}


def _set_today(day: date) -> None:
    app.dependency_overrides[local_today] = lambda: day


def seed(client: TestClient) -> None:
    def send(method: str, path: str, body: Any = None, on: date = TODAY) -> None:
        _set_today(on)
        response = client.request(method, f"/api/{quote(path)}", json=body)
        if response.is_error:
            raise RuntimeError(f"{method} {path}: {response.text}")

    created = {goal["category"] for goal in client.get("/api/goals").json()["goals"]}
    for category, goal in GOALS.items():
        if category in created:
            send("PUT", f"goals/{category}", goal)
        else:
            send("POST", "goals", goal)
    send("DELETE", f"goals/{UNUSED_GOAL}")

    for name, (color, closing_day, due_day) in CARDS.items():
        card = {"id": _id(name), "name": name, "bank": name, "color": color}
        send("POST", "cards", {**card, "closing_day": closing_day, "due_day": due_day})
    send("PUT", "limits", {"limits": LIMITS})
    send("PUT", "voucher", VOUCHER)

    rows = [("entries", row) for row in ENTRIES] + [("expenses", row) for row in EXPENSES]
    for number, (path, row) in enumerate(rows):
        send("POST", path, {"id": _id(number), **row})

    _confirm(client, send)
    for name, day in INACTIVE_CARDS.items():
        send("PUT", f"cards/{name}/active", {"active": False}, on=day)
    _set_today(TODAY)


def _confirm(client: TestClient, send: Callable[..., None]) -> None:
    """Everything due was paid on its day, except what is in LATE. Invoices, one day before."""
    done = {"settled": True}
    for month in (m for m in MONTHS if m <= format_month(TODAY)):
        answer = client.get(f"/api/months/{month}").json()
        if answer["vale"]:
            credit = {"amount": VOUCHER["monthly_credit"], "received": True}
            send("PUT", f"voucher/{month}", credit)
        for o in answer["movements"]:
            path, due_in = f"entries/{o['entry_id']}", o["settle_month"]
            key = (o["description"], due_in)
            due = date.fromisoformat(o["due_date"])
            if due <= TODAY and key not in LATE:
                send("PUT", f"{path}/settlements/{due_in}", done, on=due)
            if key in REFUNDS:
                send("PUT", f"{path}/reimbursements/{due_in}", done, on=REFUNDS[key])
        for invoice in answer["invoices"]:
            due = date.fromisoformat(invoice["due_on"])
            if invoice["entries"] and due <= TODAY:
                path = f"invoices/{invoice['card']}/{month}"
                send("PUT", path, {"paid": True}, on=due - timedelta(days=1))


def _with_known_creation(value: Any) -> Any:
    if isinstance(value, list):
        return [_with_known_creation(item) for item in value]
    if not isinstance(value, dict):
        return value
    result = {key: _with_known_creation(item) for key, item in value.items()}
    # In the months and in the backup.
    for name, id_name in (("created_at", "entry_id"), ("createdAt", "id")):
        if name in result:
            result[name] = CREATED_AT[result[id_name]].isoformat()
    return result


def record(client: TestClient) -> dict[str, Any]:
    """The answer to every path the site reads."""
    _set_today(TODAY)

    def get(path: str) -> Any:
        response = client.get(f"/api/{quote(path, safe='/?=')}")
        response.raise_for_status()
        return _with_known_creation(response.json())

    paths = ["me", "options", "entries", "cards", "voucher", "goals", "notices", "backup"]
    paths += [f"years/{year}/overview" for year in YEARS]
    paths += [f"months/{month}" for month in MONTHS]
    paths += [f"goals?month={month}" for month in MONTHS]
    paths += [f"cards/{card['payment_method']}/entries" for card in get("cards")]
    paths += [f"entries/{entry['id']}" for entry in get("entries")]
    return {path: get(path) for path in paths}


def record_demo(engine: Engine) -> dict[str, Any]:
    """Fills an empty database and records it. The app is left as it was."""

    def scratch_session() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    before = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = scratch_session
    app.dependency_overrides[current_user] = lambda: User(username="demo", display_name=PERSON_NAME)
    try:
        client = TestClient(app)
        seed(client)
        return record(client)
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(before)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output

    with scratch_database("_demo") as engine:
        recorded = record_demo(engine)

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(recorded, ensure_ascii=False), encoding="utf-8")
    print(f"{len(recorded)} respostas gravadas em {output}")


if __name__ == "__main__":
    main()
