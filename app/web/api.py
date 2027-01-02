from collections import Counter
from datetime import date
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from fastapi import Path as PathParam
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app import backup
from app.clock import local_today
from app.config import Settings
from app.domain.cards import card_key, is_card
from app.domain.enums import (
    EXPENSE_CATEGORIES,
    EXPENSE_KINDS,
    KIND_LABELS,
    SAVING_KINDS,
    Category,
    EntryKind,
    PaymentMethod,
    categories_for,
    goal_category,
)
from app.domain.goals import (
    months_left,
    percent_saved,
    remaining_amount,
    savings_history,
    total_by_account,
)
from app.domain.invoices import plan_purchase
from app.domain.months import add_months, due_date, first_day
from app.domain.schedule import last_month, occurrence_offset, takes_day
from app.domain.summary import (
    ZERO,
    invested_balance,
    saved_by_category,
)
from app.persistence import repository
from app.persistence.database import get_db
from app.persistence.models import (
    Card,
    CategoryLimit,
    Entry,
    Goal,
    Reimbursement,
    User,
    VoucherConfig,
    VoucherCreditRow,
)
from app.web import auth, schemas
from app.web.month import month_out
from app.web.notices import notices_out
from app.web.year import year_out

Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(auth.current_user)]
Today = Annotated[date, Depends(local_today)]
Year = Annotated[int, PathParam(ge=2000, le=2100)]

# Any fixed numbers, other than the lock of the imports.
GOALS_LOCK = 7_264_002
CARDS_LOCK = 7_264_003

public = APIRouter(prefix="/api")
private = APIRouter(prefix="/api", dependencies=[Depends(auth.current_user)])


# Login


@public.post("/login")
def login(data: schemas.Credentials, response: Response, db: Db) -> schemas.UserOut:
    user = auth.authenticate(db, data.username, data.password)
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Usuário ou senha não conferem. Tente de novo."
        )
    response.set_cookie(
        auth.SESSION_COOKIE,
        auth.open_session(db, user),
        max_age=int(auth.SESSION_DURATION.total_seconds()),
        httponly=True,
        samesite="strict",
        secure=Settings().session_cookie_secure,
    )
    return schemas.UserOut.model_validate(user)


@public.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    db: Db,
    token: Annotated[str | None, Cookie(alias=auth.SESSION_COOKIE)] = None,
) -> None:
    if token:
        auth.close_session(db, token)
    response.delete_cookie(auth.SESSION_COOKIE)


@private.get("/me")
def me(user: CurrentUser) -> schemas.UserOut:
    return schemas.UserOut.model_validate(user)


@private.get("/options")
def options(db: Db) -> schemas.OptionsOut:
    people = db.scalars(select(Entry.person).where(Entry.person.is_not(None)).distinct())
    goals = repository.load_goals(db)
    cards = repository.load_cards(db)
    inactive = {card.payment_method for card in cards if card.inactive_since is not None}
    methods = dict.fromkeys([*PaymentMethod, *(card.payment_method for card in cards)])

    def categories(kind: EntryKind) -> list[str]:
        return [*(goals if kind in SAVING_KINDS else ()), *categories_for(kind)]

    return schemas.OptionsOut(
        kinds=[
            schemas.KindOption(value=k, label=KIND_LABELS[k], categories=categories(k))
            for k in EntryKind
        ],
        payment_methods=[method for method in methods if method not in inactive],
        people=sorted(p for p in people if p),
        goal_names={category: goal.name for category, goal in goals.items()},
    )


# Entries


def get_by_key[T: Goal | Card](db: Session, table: type[T], key: str, **options: Any) -> T | None:
    # PostgreSQL refuses a NUL, so nothing stored has it.
    return None if "\x00" in key else db.get(table, key, **options)


def check_goal(db: Session, data: schemas.EntryData) -> None:
    if (
        data.kind in SAVING_KINDS
        and data.category != Category.SAVED_NO_GOAL
        and get_by_key(db, Goal, data.category, with_for_update={"read": True}) is None
    ):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Esta meta não existe mais.")


def check_payment_method(db: Session, data: schemas.EntryBase) -> None:
    method = data.payment_method
    if method is not None and method not in repository.payment_methods(db):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Esta forma de pagamento não existe."
        )


def check_income_month(data: schemas.EntryData, stored: Entry | None = None) -> None:
    """Counted in one month and dated in another, it would be pending in the wrong one."""
    if (
        data.kind is not EntryKind.INCOME
        or data.occurred_on is None
        or first_day(data.occurred_on) == data.start_month
    ):
        return
    # One from before this rule can still be edited.
    kept = stored and (stored.start_month, stored.occurred_on)
    if kept != (data.start_month, data.occurred_on):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "A data da receita precisa ser do mesmo mês em que ela entra.",
        )


def find_entry(db: Session, entry_id: UUID) -> Entry:
    entry = db.get(Entry, entry_id)
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lançamento não encontrado.")
    return entry


def entry_out(entry: Entry, settled_count: int) -> schemas.EntryOut:
    return schemas.EntryOut(
        **{name: getattr(entry, name) for name in schemas.EntryData.model_fields},
        id=entry.id,
        last_month=last_month(entry),
        settled_count=settled_count,
    )


def entries_out(db: Session, entries: list[Entry]) -> list[schemas.EntryOut]:
    counts = Counter(entry_id for entry_id, _ in repository.load_settled(db))
    return [entry_out(entry, counts[entry.id]) for entry in entries]


def count_settled(db: Session, entry_id: UUID) -> int:
    return sum(1 for settled_id, _ in repository.load_settled(db) if settled_id == entry_id)


@private.get("/entries")
def list_entries(db: Db) -> list[schemas.EntryOut]:
    return entries_out(db, repository.load_entries(db))


@private.get("/entries/{entry_id}")
def get_entry(entry_id: UUID, db: Db) -> schemas.EntryOut:
    return entry_out(find_entry(db, entry_id), count_settled(db, entry_id))


@private.post("/entries", status_code=status.HTTP_201_CREATED)
def create_entry(data: schemas.EntryCreate, db: Db) -> schemas.EntryOut:
    check_goal(db, data)
    check_payment_method(db, data)
    check_income_month(data)
    values = data.model_dump(exclude={"settled", "reimbursed"})
    repository.create_entry(db, values, settled=data.settled, reimbursed=data.reimbursed)
    db.commit()
    return get_entry(data.id, db)


def check_near_today(day: date, today: date) -> None:
    """So far away, it is more likely to be a typing mistake."""

    def shifted(years: int) -> date:
        return due_date(add_months(first_day(today), 12 * years), today.day)

    if not shifted(-5) <= day <= shifted(1):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Confira a data: aceitamos de 5 anos atrás até 1 ano à frente.",
        )


def planned_dates(db: Session, data: schemas.ExpenseData, bought: date) -> dict[str, Any]:
    """When a purchase counts: on a card, by the invoice in which it enters."""
    dates = None
    if is_card(data.payment_method):
        card = db.get(Card, data.payment_method)
        dates = card and card.dates
        if dates is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "Informe o fechamento e o vencimento deste cartão antes de lançar.",
            )
    first_month, day = plan_purchase(data.kind, bought, dates)
    return {
        "start_month": add_months(first_month, data.paid_before),
        "day": day,
        "occurred_on": bought if takes_day(data.kind, data.payment_method) else None,
    }


@private.post("/expenses", status_code=status.HTTP_201_CREATED)
def create_expense(data: schemas.ExpenseIn, db: Db, today: Today) -> schemas.EntryOut:
    """The same id again changes nothing, and answers what is stored."""
    if db.get(Entry, data.id) is not None:
        return get_entry(data.id, db)
    check_payment_method(db, data)
    check_near_today(data.occurred_on, today)
    values = data.model_dump() | planned_dates(db, data, data.occurred_on)
    repository.create_entry(db, values, settled=False, reimbursed=False)
    db.commit()
    return get_entry(data.id, db)


@private.put("/entries/{entry_id}")
def update_entry(entry_id: UUID, data: schemas.EntryData, db: Db) -> schemas.EntryOut:
    entry = find_entry(db, entry_id)
    check_goal(db, data)
    check_payment_method(db, data)
    check_income_month(data, entry)
    values = data.model_dump()
    if data.kind is EntryKind.CONTRIBUTION and "saved_from" not in data.model_fields_set:
        del values["saved_from"]  # A form without the field does not erase it.
    for name, value in values.items():
        setattr(entry, name, value)
    repository.drop_settlements_outside_schedule(db, entry)
    db.commit()
    return get_entry(entry_id, db)


@private.put("/expenses/{entry_id}")
def update_expense(
    entry_id: UUID, data: schemas.ExpenseData, db: Db, today: Today
) -> schemas.EntryOut:
    """Its invoice and its months only change with what decides them."""
    entry = find_entry(db, entry_id)
    if entry.kind not in EXPENSE_KINDS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Este lançamento não é um gasto."
        )
    check_payment_method(db, data)
    known = purchase_day(entry)
    moved = (data.kind, data.payment_method, data.occurred_on) != (
        entry.kind,
        entry.payment_method,
        known,
    ) or (known is not None and data.paid_before != entry.paid_before)
    values = data.model_dump(exclude={"occurred_on"})
    if moved:
        if data.occurred_on is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "Escreva quando foi a compra."
            )
        if data.occurred_on != known:
            check_near_today(data.occurred_on, today)
        values |= planned_dates(db, data, data.occurred_on)
    for name, value in values.items():
        setattr(entry, name, value)
    repository.drop_settlements_outside_schedule(db, entry)
    db.commit()
    return get_entry(entry_id, db)


def purchase_day(entry: Entry) -> date | None:
    """The day of a purchase. None when only its due date is known."""
    if entry.occurred_on is not None:
        return entry.occurred_on
    if is_card(entry.payment_method) or entry.kind is EntryKind.INSTALLMENT:
        return None
    return due_date(entry.start_month, entry.day)


@private.delete("/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(entry_id: UUID, db: Db) -> None:
    db.delete(find_entry(db, entry_id))
    db.commit()


@private.put("/entries/{entry_id}/settlements/{month}", status_code=status.HTTP_204_NO_CONTENT)
def settle(
    entry_id: UUID, month: schemas.Month, data: schemas.SettlementIn, db: Db, today: Today
) -> None:
    entry = find_entry(db, entry_id)
    if occurrence_offset(entry, month) is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Este lançamento não acontece neste mês."
        )
    repository.set_settled(db, entry_id, month, data.settled, today=today)
    db.commit()


@private.put("/entries/{entry_id}/reimbursements/{month}", status_code=status.HTTP_204_NO_CONTENT)
def reimburse(
    entry_id: UUID, month: schemas.Month, data: schemas.SettlementIn, db: Db, today: Today
) -> None:
    entry = find_entry(db, entry_id)
    if entry.person is None or occurrence_offset(entry, month) is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Não há reembolso a receber neste mês."
        )
    repository.set_settled(db, entry_id, month, data.settled, Reimbursement, today=today)
    db.commit()


# Monthly and yearly views


@private.get("/months/{month}")
def get_month(month: schemas.Month, db: Db, today: Today) -> schemas.MonthOut:
    return month_out(db, month, today)


@private.get("/notices")
def get_notices(db: Db, today: Today) -> schemas.NoticesOut:
    return notices_out(db, today)


@private.get("/years/{year}/overview")
def get_year_overview(year: Year, db: Db, today: Today) -> schemas.YearOverviewOut:
    return year_out(db, year, today)


# Backup


async def uploaded_backup(request: Request) -> backup.BackupFile:
    content = bytearray()
    async for chunk in request.stream():
        content += chunk
        if len(content) > backup.MAX_BYTES:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "O arquivo passa de 20 MB.")
    try:
        return backup.read_backup(bytes(content))
    except backup.BackupError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error


@private.get("/backup")
def download_backup(db: Db, today: Today) -> Response:
    return Response(
        backup.export_backup(db, today),
        media_type="application/json",
        headers={
            "Content-Disposition": 'attachment; filename="PigBot_financas_backup.json"',
            "Cache-Control": "no-store",
        },
    )


@private.post("/backup")
def upload_backup(
    file: Annotated[backup.BackupFile, Depends(uploaded_backup)],
    db: Db,
    replace: bool = False,
    dry_run: bool = True,
) -> backup.ImportResult:
    """Without dry_run=false, only tells what would change."""
    try:
        result = backup.import_backup(db, file, replace=replace, dry_run=dry_run)
    except backup.BackupError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    db.commit()
    return result


# Voucher


@private.get("/voucher")
def get_voucher_config(db: Db) -> schemas.VoucherConfigData | None:
    config = db.get(VoucherConfig, 1)
    return config and schemas.VoucherConfigData.model_validate(config)


@private.put("/voucher")
def put_voucher_config(data: schemas.VoucherConfigData, db: Db) -> schemas.VoucherConfigData:
    current = db.get(VoucherConfig, 1)
    if current:
        # Months with the standard credit follow it. The others keep their own amount.
        db.execute(
            update(VoucherCreditRow)
            .where(VoucherCreditRow.amount == current.monthly_credit)
            .values(amount=data.monthly_credit)
        )
    db.merge(VoucherConfig(id=1, **data.model_dump()))
    db.commit()
    return data


# Cards and invoices


def find_card(db: Session, payment_method: str) -> Card:
    card = get_by_key(db, Card, payment_method)
    if card is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cartão não encontrado.")
    return card


@private.get("/cards")
def get_cards(db: Db) -> list[schemas.CardOut]:
    return [schemas.CardOut.model_validate(card) for card in repository.load_cards(db)]


@private.post("/cards", status_code=status.HTTP_201_CREATED)
def create_card(data: schemas.CardCreate, db: Db) -> schemas.CardOut:
    # One at a time, so that two cards never get the same key.
    db.execute(select(func.pg_advisory_xact_lock(CARDS_LOCK)))
    card = db.scalars(select(Card).filter_by(request_id=data.id)).one_or_none()
    if card is None:
        card = Card(
            payment_method=card_key(data.name, db.scalars(select(Card.payment_method))),
            request_id=data.id,
            **data.model_dump(exclude={"id"}),
        )
        db.add(card)
        db.commit()
    return schemas.CardOut.model_validate(card)


@private.put("/cards/{payment_method}", status_code=status.HTTP_204_NO_CONTENT)
def put_card(payment_method: str, data: schemas.CardIn, db: Db) -> None:
    """New dates are only for new purchases: each entry keeps the invoice it had."""
    card = find_card(db, payment_method)
    for name, value in data.model_dump().items():
        setattr(card, name, value)
    db.commit()


@private.put("/cards/{payment_method}/active", status_code=status.HTTP_204_NO_CONTENT)
def put_card_active(payment_method: str, data: schemas.CardActiveIn, db: Db, today: Today) -> None:
    card = find_card(db, payment_method)
    card.inactive_since = None if data.active else card.inactive_since or today
    db.commit()


@private.get("/cards/{payment_method}/entries")
def get_card_entries(payment_method: str, db: Db) -> list[schemas.EntryOut]:
    find_card(db, payment_method)
    return entries_out(db, repository.load_purchases(db, payment_method))


@private.put("/invoices/{payment_method}/{month}", status_code=status.HTTP_204_NO_CONTENT)
def put_invoice(
    payment_method: str, month: schemas.Month, data: schemas.InvoiceIn, db: Db, today: Today
) -> None:
    find_card(db, payment_method)
    repository.set_invoice_paid(db, payment_method, month, data.paid, today)
    db.commit()


# Limits and goals


@private.put("/voucher/{month}", status_code=status.HTTP_204_NO_CONTENT)
def put_voucher_credit(month: schemas.Month, data: schemas.VoucherCreditIn, db: Db) -> None:
    db.merge(VoucherCreditRow(month=month, **data.model_dump()))
    db.commit()


@private.put("/limits/{category}", status_code=status.HTTP_204_NO_CONTENT)
def put_limit(category: Category, data: schemas.LimitIn, db: Db) -> None:
    if category not in EXPENSE_CATEGORIES:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Só categorias de gasto têm limite."
        )
    save_limit(db, category, data.amount)
    db.commit()


def save_limit(db: Session, category: Category, amount: Decimal | None) -> None:
    if amount is None:
        db.execute(delete(CategoryLimit).filter_by(category=category))
    else:
        statement = insert(CategoryLimit).values(category=category, amount=amount)
        db.execute(
            statement.on_conflict_do_update(
                index_elements=[CategoryLimit.category], set_={"amount": amount}
            )
        )


@private.put("/limits", status_code=status.HTTP_204_NO_CONTENT)
def put_limits(data: schemas.LimitsIn, db: Db) -> None:
    # Always in the same order, so that two requests never wait for each other.
    for category, amount in sorted(data.limits.items()):
        save_limit(db, category, amount)
    db.commit()


@private.get("/goals")
def get_goals(db: Db, month: schemas.Month | None = None) -> schemas.GoalsOut:
    """Goals with what had been saved by the end of the month, or in total without one."""
    entries, settled = repository.load_entries(db), repository.load_settled(db)
    saved_entries = saved_by_category(entries, settled, month)
    stored = repository.load_goals(db)

    def goal_out(goal: Goal) -> schemas.GoalOut:
        saved = goal.initial + saved_entries.pop(goal.category, ZERO)
        remaining = remaining_amount(goal.target, saved)
        return schemas.GoalOut(
            category=goal.category,
            name=goal.name,
            target=goal.target,
            initial=goal.initial,
            saved=saved,
            monthly=goal.monthly,
            remaining=remaining,
            percent=percent_saved(goal.target, saved),
            months_left=months_left(remaining, goal.monthly),
        )

    goals = [goal_out(goal) for goal in stored.values()]
    invested = invested_balance(entries, settled, repository.load_initial_investment(db), month)
    without_goal = sum(saved_entries.values(), invested)
    history = savings_history(entries, settled, month)
    # Nobody records the account of these.
    elsewhere = sum((goal.initial for goal in goals), invested)
    return schemas.GoalsOut(
        goals=goals,
        without_goal=without_goal,
        total=sum((goal.saved for goal in goals), without_goal),
        completed=sum(goal.target is not None and goal.saved >= goal.target for goal in goals),
        accounts=[
            schemas.AccountTotal(account=account, total=total)
            for account, total in total_by_account(history, elsewhere)
        ],
        history=[
            schemas.SavingOut(
                entry_id=item.entry_id,
                date=item.date,
                goal=stored[item.category].name if item.category in stored else None,
                saved_from=item.saved_from,
                account=item.account,
                amount=item.amount,
            )
            for item in history
        ],
    )


def check_goal_name(db: Session, name: str, category: str | None = None) -> None:
    same_name = select(Goal.category).where(func.lower(Goal.name) == name.lower())
    if any(other != category for other in db.scalars(same_name)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe uma meta com este nome.")


@private.post("/goals", status_code=status.HTTP_201_CREATED)
def create_goal(data: schemas.GoalIn, db: Db) -> None:
    # One at a time, so that sending the same goal twice creates it once.
    db.execute(select(func.pg_advisory_xact_lock(GOALS_LOCK)))
    check_goal_name(db, data.name)
    category = goal_category(data.name, repository.load_goals(db))
    db.add(Goal(category=category, **data.model_dump()))
    db.commit()


# The category is a path because the name of a goal may have a slash.
@private.put("/goals/{category:path}", status_code=status.HTTP_204_NO_CONTENT)
def put_goal(category: str, data: schemas.GoalIn, db: Db) -> None:
    db.execute(select(func.pg_advisory_xact_lock(GOALS_LOCK)))
    goal = find_goal(db, category)
    check_goal_name(db, data.name, category)
    values = data.model_dump()
    if "monthly" not in data.model_fields_set:
        del values["monthly"]  # A form without the field does not erase it.
    for name, value in values.items():
        setattr(goal, name, value)
    db.commit()


@private.delete("/goals/{category:path}", status_code=status.HTTP_204_NO_CONTENT)
def delete_goal(category: str, db: Db) -> None:
    """The savings stay, without a goal."""
    goal = find_goal(db, category)
    db.execute(
        update(Entry).where(Entry.category == category).values(category=Category.SAVED_NO_GOAL)
    )
    db.delete(goal)
    db.commit()


def find_goal(db: Session, category: str) -> Goal:
    goal = get_by_key(db, Goal, category, with_for_update=True)
    if goal is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Meta não encontrada.")
    return goal
