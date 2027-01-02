import unicodedata
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Self
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
    model_validator,
)

from app.domain.bills import BillKind
from app.domain.cards import KEY_LENGTH, CardColor
from app.domain.enums import (
    CATEGORY_LENGTH,
    EXPENSE_CATEGORIES,
    EXPENSE_KINDS,
    Category,
    EntryKind,
    is_valid_category,
)
from app.domain.goals import ACCUMULATED
from app.domain.insights import Mood, RemarkKind
from app.domain.invoices import InvoiceStatus
from app.domain.months import first_day, format_month, parse_month
from app.domain.notices import ChangeKind
from app.domain.schedule import REPEATING_KINDS, takes_day
from app.domain.year import GroupKey, MonthState

Month = Annotated[
    date,
    BeforeValidator(lambda v: parse_month(v) if isinstance(v, str) else v),
    AfterValidator(first_day),
    PlainSerializer(format_month, return_type=str, when_used="json"),
]
Amount = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
AmountOrZero = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]


def blank_control_characters(text: str) -> str:
    return "".join(" " if unicodedata.category(char) == "Cc" else char for char in text)


def _refuse_nul(text: str) -> str:
    if "\x00" in text:  # PostgreSQL cannot store it.
        raise ValueError("O texto tem caracteres inválidos.")
    return text


# Refusing them would keep an old entry that has one from being saved again.
ShortText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=80),
    BeforeValidator(lambda v: blank_control_characters(v) if isinstance(v, str) else v),
]
Day = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 12, 31))]


class Credentials(BaseModel):
    username: str = Field(max_length=50)
    password: str = Field(max_length=200)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    display_name: str


class EntryBase(BaseModel):
    """What every way of registering an entry asks for."""

    kind: EntryKind
    description: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
        AfterValidator(_refuse_nul),
    ]
    category: str = Field(max_length=CATEGORY_LENGTH)
    # Who saves it must check that it exists: cards are in the database.
    payment_method: str | None = Field(default=None, max_length=KEY_LENGTH)
    amount: Amount
    total_months: int | None = Field(default=None, ge=1, le=120)
    paid_before: int = Field(default=0, ge=0)
    person: ShortText | None = None

    @model_validator(mode="after")
    def check_kind_rules(self) -> Self:
        if not is_valid_category(self.kind, self.category):
            raise ValueError("Esta categoria não vale para o tipo escolhido.")
        if self.kind in EXPENSE_KINDS:
            if self.payment_method is None:
                raise ValueError("Informe a forma de pagamento.")
        elif self.person is not None:
            raise ValueError("Só gastos podem ser de terceiros.")

        if self.kind is EntryKind.INSTALLMENT:
            if self.total_months is None:
                raise ValueError("Informe o total de parcelas.")
            if self.paid_before >= self.total_months:
                raise ValueError("As parcelas já pagas devem ser menos que o total.")
        else:
            if self.paid_before:
                raise ValueError("Só compras parceladas têm parcelas já pagas.")
            if self.total_months is not None and self.kind not in REPEATING_KINDS:
                raise ValueError("Este tipo acontece uma única vez.")
        return self


class EntryData(EntryBase):
    start_month: Month
    day: int = Field(ge=1, le=31)
    # The day it happened. For a fixed expense on a card, the day of the first charge.
    occurred_on: Day | None = None
    saved_from: ShortText | None = None

    @model_validator(mode="after")
    def check_day_and_origin(self) -> Self:
        if self.occurred_on is not None and not takes_day(self.kind, self.payment_method):
            raise ValueError("Lançamentos fixos acontecem todo mês, sem uma data única.")
        if self.saved_from is not None:
            if self.kind is not EntryKind.CONTRIBUTION:
                raise ValueError("Só aportes dizem de onde saiu o dinheiro.")
            if self.saved_from == ACCUMULATED:
                raise ValueError("Dinheiro acumulado entra como saldo inicial, não como aporte.")
        return self


class EntryCreate(EntryData):
    id: UUID
    # Confirm the first month together with the creation.
    settled: bool = False
    reimbursed: bool = False


class ExpenseData(EntryBase):
    """A purchase as the person tells it. The server finds out its first month and its day."""

    occurred_on: Day | None  # None keeps unknown the day of a card purchase.

    @model_validator(mode="after")
    def check_expense(self) -> Self:
        if self.kind not in EXPENSE_KINDS:
            raise ValueError("Aqui só entram gastos.")
        return self


class ExpenseIn(ExpenseData):
    id: UUID
    occurred_on: Day


class EntryOut(BaseModel):
    """What is stored, without the rules of EntryData: older entries may not follow them."""

    id: UUID
    kind: EntryKind
    description: str
    category: str
    payment_method: str | None
    amount: Decimal
    start_month: Month
    day: int
    total_months: int | None
    paid_before: int
    person: str | None
    occurred_on: date | None
    saved_from: str | None
    last_month: Month | None
    settled_count: int


class SettlementIn(BaseModel):
    settled: bool


class OccurrenceOut(BaseModel):
    entry_id: UUID
    kind: EntryKind
    description: str
    category: str
    payment_method: str | None
    amount: Decimal
    due_date: date
    occurred_on: date | None
    installment: int | None
    total_months: int | None
    person: str | None
    settled: bool
    reimbursed: bool
    created_at: datetime


class MoneyOut(BaseModel):
    """The money we have. An empty month has zeros, and never an error."""

    model_config = ConfigDict(from_attributes=True)

    month: Month
    carried: Decimal
    salary: Decimal
    salary_pending: Decimal  # Every income whose day has not come, one-off ones too.
    extra: Decimal
    saved: Decimal
    fixed: Decimal
    installments: Decimal
    single: Decimal
    by_category: dict[str, Decimal]
    forecast: bool  # A future month, where every income already counts.
    received: Decimal
    spent: Decimal
    balance: Decimal
    mood: Mood


class SalaryOut(BaseModel):
    entry_id: UUID
    description: str
    amount: Decimal
    due_date: date
    received: bool  # Its day has come. Nobody confirms it.


class MovementOut(OccurrenceOut):
    """An entry in the month in which it counts, which may be before its invoice."""

    # The month of its confirmations: the one to use in /settlements and /reimbursements.
    settle_month: Month
    # Its day in this month. None for a card purchase of which only the invoice is known.
    charged_on: date | None


class SpendingOut(BaseModel):
    category: str
    spent: Decimal  # From the money we have: no voucher, and nothing bought for other people.
    limit: Decimal | None
    remaining: Decimal | None  # Negative when it went over the limit.


class KindTotalOut(BaseModel):
    kind: EntryKind
    total: Decimal
    count: int
    examples: list[str]


class InvoiceOut(BaseModel):
    """Closing, due day and progress are None when the card has no dates."""

    model_config = ConfigDict(from_attributes=True)

    card: str
    month: Month  # The one in which it is due.
    status: InvoiceStatus | None  # None when it is not paid and the card has no dates.
    closes_on: date | None
    due_on: date | None
    paid_on: date | None  # None also when it was paid on an unknown day.
    progress: int | None
    total: Decimal
    ours: Decimal
    others: Decimal
    entries: list[MovementOut]


class VoucherMonthOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    carried: Decimal
    credit: Decimal
    credit_received: bool  # False in a future month, whose balance counts the credit anyway.
    credit_day: int
    spent: Decimal  # Purchases for other people too.
    balance: Decimal


class MonthAmountOut(BaseModel):
    month: Month
    amount: Decimal


class ReceivableOut(BaseModel):
    entry_id: UUID
    settle_month: Month
    person: str
    description: str
    payment_method: str
    amount: Decimal
    received: bool
    received_on: date | None  # None also when it was received on an unknown day.


class BillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    kind: BillKind
    entry_id: UUID | None  # Of a fixed expense, to confirm it.
    month: Month  # The one in which it is confirmed. It may be before the month on screen.
    name: str
    category: str | None
    card: str | None
    due_on: date | None  # None for a card without dates.
    paid: bool
    paid_on: date | None  # None also when it was paid on an unknown day.
    amount: Decimal
    late: bool


class RemarkOut(BaseModel):
    """The site writes the sentence."""

    model_config = ConfigDict(from_attributes=True)

    kind: RemarkKind
    category: str | None  # None when it is about the whole month.
    amount: Decimal | None
    # The one compared with, or the one that follows a closed month.
    month: Month | None


class MonthOut(BaseModel):
    today: date
    money: MoneyOut
    salaries: list[SalaryOut]
    movements: list[MovementOut]
    spending: list[SpendingOut]
    kinds: list[KindTotalOut]
    invoices: list[InvoiceOut]
    vale: VoucherMonthOut | None
    upcoming_installments: list[MonthAmountOut]
    receivables: list[ReceivableOut]
    bills: list[BillOut]
    remarks: list[RemarkOut]


class ChangeOut(BaseModel):
    """Something that happened in the month. The site writes the sentence."""

    model_config = ConfigDict(from_attributes=True)

    kind: ChangeKind
    name: str | None  # None when it was saved without a goal.
    amount: Decimal
    date: date
    saved_from: str | None


class NoticesOut(BaseModel):
    today: date
    pending: list[BillOut]  # Late, or due in a few days.
    remarks: list[RemarkOut]
    changes: list[ChangeOut]


class YearMonthMoneyOut(MoneyOut):
    state: MonthState
    free: Decimal | None  # As in the next months. Only for a forecast.


class YearAmounts(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    until_today: Decimal
    # Before the first one comes, the amount of the entry. Zero for what comes only once.
    monthly: Decimal
    until_december: Decimal


class YearLineOut(YearAmounts):
    name: str
    icon: str  # A file of the icons of the design, without the extension.
    separate: bool  # The voucher: on screen, but out of the sums.
    ended: bool  # It has no more months, so it is out of the monthly sum only.


class GroupOut(YearAmounts):
    """Its amounts are the sum of the lines that are not separate.

    The monthly one also leaves out the lines that have ended, to stay close to a real month.
    """

    key: GroupKey
    lines: list[YearLineOut]


class YearCategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category: str
    total: Decimal
    percent: int  # Together they add up to 100.
    monthly: Decimal


class UpcomingMonthOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    month: Month
    free: Decimal  # Expected salaries less what is committed. Negative when they are not enough.
    committed: Decimal


class YearOverviewOut(BaseModel):
    """The totals stop today. A year without entries has zeros and empty lists."""

    year: int
    today: date
    carried: Decimal
    received: Decimal
    spent: Decimal
    fixed: Decimal
    installments: Decimal
    single: Decimal
    saved: Decimal
    balance: Decimal
    average: Decimal
    installments_average: Decimal
    # Of closed months with expenses. None when there are not two to compare.
    most_expensive: MonthAmountOut | None
    cheapest: MonthAmountOut | None
    installment_share: int
    receivable: Decimal
    groups: list[GroupOut]
    months: list[YearMonthMoneyOut]
    categories: list[YearCategoryOut]
    upcoming: list[UpcomingMonthOut]


class VoucherCreditIn(BaseModel):
    amount: AmountOrZero
    received: bool


class VoucherConfigData(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    start_month: Month
    opening_balance: AmountOrZero
    monthly_credit: AmountOrZero
    credit_day: int = Field(ge=1, le=31)


class CardIn(BaseModel):
    name: ShortText
    bank: ShortText
    color: CardColor
    closing_day: int | None = Field(ge=1, le=31)
    due_day: int | None = Field(ge=1, le=31)

    @model_validator(mode="after")
    def check_days(self) -> Self:
        if (self.closing_day is None) != (self.due_day is None):
            raise ValueError("Informe o fechamento e o vencimento.")
        return self


class CardCreate(CardIn):
    id: UUID


class CardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    payment_method: str
    name: str
    bank: str
    color: CardColor
    closing_day: int | None
    due_day: int | None
    inactive_since: date | None


class CardActiveIn(BaseModel):
    active: bool


class InvoiceIn(BaseModel):
    paid: bool


class LimitIn(BaseModel):
    amount: Amount | None


class LimitsIn(BaseModel):
    """None takes the limit away. A category left out keeps its own."""

    limits: dict[Category, Amount | None]

    @model_validator(mode="after")
    def check_categories(self) -> Self:
        if not set(self.limits) <= set(EXPENSE_CATEGORIES):
            raise ValueError("Só categorias de gasto têm limite.")
        return self


class GoalIn(BaseModel):
    name: ShortText
    target: Amount | None
    initial: AmountOrZero = Decimal(0)
    monthly: Amount | None = None


class GoalOut(BaseModel):
    category: str
    name: str
    target: Decimal | None
    initial: Decimal
    saved: Decimal
    monthly: Decimal | None
    remaining: Decimal | None
    percent: int | None
    months_left: int | None


class AccountTotal(BaseModel):
    account: str | None  # None when it is unknown.
    total: Decimal


class SavingOut(BaseModel):
    entry_id: UUID
    date: date
    goal: str | None  # None when it was saved without a goal.
    saved_from: str | None
    account: str | None
    amount: Decimal


class GoalsOut(BaseModel):
    goals: list[GoalOut]
    without_goal: Decimal  # With what is invested.
    total: Decimal
    completed: int
    accounts: list[AccountTotal]
    history: list[SavingOut]


class KindOption(BaseModel):
    value: EntryKind
    label: str
    categories: list[str]


class OptionsOut(BaseModel):
    kinds: list[KindOption]
    payment_methods: list[str]
    people: list[str]
    goal_names: dict[str, str]  # By category, for the goals that have been renamed.
