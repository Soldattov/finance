"""Упчёт денег без зависимости от графического интерфейса.

В SQLite суммы хранятся целыми копейками: float для денег не используется.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
import re
import sqlite3


INCOME = "Доход"
EXPENSE = "Расход"
KINDS = (INCOME, EXPENSE)
MAX_AMOUNT = Decimal("999999999.99")


def parse_amount(value: str) -> int:
    """Проверить положительную сумму и вернуть целое число копеек."""
    if not isinstance(value, str):
        raise ValueError("Введите сумму числом, например 1500,50.")
    value = value.strip()
    if not re.fullmatch(r"[0-9]{1,9}([.,][0-9]{1,2})?", value):
        raise ValueError("Сумма: от 0,01 до 999999999,99, не более двух знаков после запятой.")
    amount = Decimal(value.replace(",", "."))
    if not Decimal("0") < amount <= MAX_AMOUNT:
        raise ValueError("Сумма должна быть больше нуля и не превышать 999999999,99.")
    return int(amount * 100)


def parse_date(value: str) -> date:
    """Проверить календарную дату в формате ДД.ММ.ГГГГ."""
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{2}\.[0-9]{2}\.[0-9]{4}", value.strip()):
        raise ValueError("Введите дату в формате ДД.ММ.ГГГГ.")
    try:
        day, month, year = map(int, value.strip().split("."))
        return date(year, month, day)
    except ValueError as exc:
        raise ValueError("Такой календарной даты не существует.") from exc


def validate_month(value: str | None) -> str | None:
    """Месяц фильтра в формате ГГГГ-ММ либо None (вся история)."""
    if value is None:
        return None
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}", value):
        raise ValueError("Введите месяц в формате ГГГГ-ММ, например 2026-11.")
    try:
        date.fromisoformat(value + "-01")
    except ValueError as exc:
        raise ValueError("Укажите существующий месяц и год.") from exc
    return value


def format_money(cents: int) -> str:
    """Отформатировать копейки без потери точности, в том числе отрицательный баланс."""
    rubles, remainder = divmod(abs(cents), 100)
    whole = f"{rubles:,}".replace(",", " ")
    return f"{'-' if cents < 0 else ''}{whole},{remainder:02d} ₽"


@dataclass(frozen=True)
class Transaction:
    id: int
    date: date
    kind: str
    category: str
    amount_cents: int
    note: str


@dataclass(frozen=True)
class Summary:
    income_cents: int
    expense_cents: int

    @property
    def balance_cents(self) -> int:
        return self.income_cents + self.expense_cents


class FinanceBook:
    """Хранилище операций. Все проверки выполняются до записи в базу."""

    def __init__(self, database: str | Path):
        self._connection = sqlite3.connect(str(database))
        self._connection.row_factory = sqlite3.Row
        try:
            with self._connection:
                self._connection.execute(
                    """CREATE TABLE IF NOT EXISTS transactions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        occurred_on TEXT NOT NULL,
                        kind TEXT NOT NULL CHECK (kind IN ('Доход', 'Расход')),
                        category TEXT NOT NULL,
                        amount_cents INTEGER NOT NULL
                            CHECK (amount_cents > 0 AND amount_cents <= 99999999999),
                        note TEXT NOT NULL DEFAULT ''
                    )"""
                )
        except sqlite3.Error:
            self._connection.close()
            raise

    def close(self) -> None:
        self._connection.close()

    def add_transaction(
        self, occurred_on: str, kind: str, category: str, amount: str, note: str = ""
    ) -> int:
        operation_date = parse_date(occurred_on)
        if kind not in KINDS:
            raise ValueError("Выберите тип операции: Доход или Расход.")
        if not isinstance(category, str) or not category.strip():
            raise ValueError("Укажите категорию операции.")
        category = category.strip()
        if len(category) > 50:
            raise ValueError("Категория должна содержать не более 50 символов.")
        if not isinstance(note, str) or len(note.strip()) > 200:
            raise ValueError("Комментарий должен содержать не более 200 символов.")
        cents = parse_amount(amount)
        with self._connection:
            cursor = self._connection.execute(
                """INSERT INTO transactions
                   (occurred_on, kind, category, amount_cents, note)
                   VALUES (?, ?, ?, ?, ?)""",
                (operation_date.isoformat(), kind, category, cents, note.strip()),
            )
        return cursor.lastrowid

    def list_transactions(self, month: str | None = None) -> list[Transaction]:
        month = validate_month(month)
        query = "SELECT * FROM transactions"
        parameters = ()
        if month is not None:
            query += " WHERE substr(occurred_on, 1, 7) = ?"
            parameters = (month,)
        query += " ORDER BY occurred_on DESC, id DESC"
        return [
            Transaction(
                id=row["id"],
                date=date.fromisoformat(row["occurred_on"]),
                kind=row["kind"],
                category=row["category"],
                amount_cents=row["amount_cents"],
                note=row["note"],
            )
            for row in self._connection.execute(query, parameters)
        ]

    def summary(self, month: str | None = None) -> Summary:
        transactions = self.list_transactions(month)
        income = sum(t.amount_cents for t in transactions if t.kind == INCOME)
        expense = sum(t.amount_cents for t in transactions if t.kind == EXPENSE)
        return Summary(income, expense)

    def delete_transaction(self, transaction_id: int) -> None:
        with self._connection:
            cursor = self._connection.execute(
                "DELETE FROM transactions WHERE id = ?", (transaction_id,)
            )
            if cursor.rowcount == 0:
                raise ValueError("Операция не найдена. Обновите список.")
