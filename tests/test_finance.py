"""Осмысленные тесты расчётов и SQLite, не требующие tkinter и экрана."""

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from finance.core import (
    EXPENSE, INCOME, FinanceBook, Summary, format_money, parse_amount,
    parse_date, validate_month,
)


class MoneyTests(unittest.TestCase):
    def test_whole_rubles(self):
        self.assertEqual(parse_amount("1500"), 150000)

    def test_comma_and_dot(self):
        self.assertEqual(parse_amount("1250,45"), 125045)
        self.assertEqual(parse_amount("1250.45"), 125045)

    def test_single_fractional_digit(self):
        self.assertEqual(parse_amount("12,5"), 1250)

    def test_spaces_around_amount(self):
        self.assertEqual(parse_amount(" 10,01 "), 1001)

    def test_one_kopeck_and_upper_limit(self):
        self.assertEqual(parse_amount("0,01"), 1)
        self.assertEqual(parse_amount("999999999.99"), 99999999999)

    def test_invalid_amounts(self):
        for value in ("", " ", "0", "0,00", "-1", "+1", "abc", "1.234",
                      "NaN", "Infinity", "1e3", "1 000", "1,2.3", "1000000000", None):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    parse_amount(value)

    def test_money_format(self):
        self.assertEqual(format_money(123456789), "1 234 567,89 ₽")
        self.assertEqual(format_money(-1), "-0,01 ₽")
        self.assertEqual(format_money(0), "0,00 ₽")


class DateTests(unittest.TestCase):
    def test_valid_leap_day(self):
        self.assertEqual(parse_date("29.02.2024"), date(2024, 2, 29))

    def test_invalid_dates(self):
        for value in ("29.02.2025", "31.04.2026", "01.13.2026", "01.01.0000",
                      "2026-11-26", "1.1.2026", "", None):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    parse_date(value)

    def test_valid_month(self):
        self.assertEqual(validate_month("2026-11"), "2026-11")
        self.assertIsNone(validate_month(None))

    def test_invalid_months(self):
        for value in ("2026-13", "2026-00", "0000-01", "26-11", "2026-1", "", "2026-11' OR 1=1 --"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_month(value)


class FinanceBookTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "test.db"
        self.book = FinanceBook(self.path)
        self.addCleanup(self.book.close)

    def add_income(self, amount="50000", occurred_on="01.11.2026"):
        return self.book.add_transaction(occurred_on, INCOME, "Зарплата", amount)

    def add_expense(self, amount="1500,50", occurred_on="02.11.2026"):
        return self.book.add_transaction(occurred_on, EXPENSE, "Продукты", amount)

    def test_empty_book(self):
        self.assertEqual(self.book.list_transactions(), [])
        self.assertEqual(self.book.summary(), Summary(0, 0))

    def test_save_transaction_fields(self):
        identifier = self.book.add_transaction("26.11.2026", INCOME, " Подработка ", "2500,50", " Проект ")
        transaction = self.book.list_transactions()[0]
        self.assertEqual(transaction.id, identifier)
        self.assertEqual(transaction.date, date(2026, 11, 26))
        self.assertEqual(transaction.kind, INCOME)
        self.assertEqual(transaction.category, "Подработка")
        self.assertEqual(transaction.amount_cents, 250050)
        self.assertEqual(transaction.note, "Проект")

    def test_income_expense_and_balance(self):
        self.add_income()
        self.add_income("5000")
        self.add_expense()
        self.add_expense("10000")
        totals = self.book.summary()
        self.assertEqual(totals.income_cents, 5500000)
        self.assertEqual(totals.expense_cents, 1150050)
        self.assertEqual(totals.balance_cents, 4349950)

    def test_expenses_can_exceed_income(self):
        self.add_income("100")
        self.add_expense("150")
        self.assertEqual(self.book.summary().balance_cents, -5000)

    def test_money_has_no_float_rounding_error(self):
        self.add_income("0.10")
        self.add_income("0.20")
        self.add_expense("0.30")
        self.assertEqual(self.book.summary().balance_cents, 0)

    def test_month_filter_includes_both_boundaries(self):
        self.add_income("100", "31.10.2026")
        self.add_income("200", "01.11.2026")
        self.add_expense("50", "30.11.2026")
        self.add_income("300", "01.12.2026")
        self.assertEqual(len(self.book.list_transactions("2026-11")), 2)
        self.assertEqual(self.book.summary("2026-11"), Summary(20000, 5000))
        self.assertEqual(len(self.book.list_transactions()), 4)

    def test_month_filter_distinguishes_years(self):
        self.add_income("100", "01.11.2025")
        self.add_income("200", "01.11.2026")
        self.assertEqual(self.book.summary("2026-11").income_cents, 20000)

    def test_empty_month_has_zero_totals(self):
        self.add_income()
        self.assertEqual(self.book.summary("2026-12"), Summary(0, 0))

    def test_sort_by_date_then_newest_id(self):
        first = self.add_income("1", "01.11.2026")
        second = self.add_income("2", "03.11.2026")
        third = self.add_income("3", "03.11.2026")
        self.assertEqual([t.id for t in self.book.list_transactions()], [third, second, first])

    def test_delete_recalculates_totals(self):
        self.add_income("1000")
        identifier = self.add_expense("200")
        self.book.delete_transaction(identifier)
        self.assertEqual(self.book.summary(), Summary(100000, 0))
        self.assertEqual(len(self.book.list_transactions()), 1)

    def test_delete_missing_transaction(self):
        with self.assertRaises(ValueError):
            self.book.delete_transaction(12345)

    def test_data_persists_after_reopening(self):
        self.add_income("99,99")
        self.book.close()
        reopened = FinanceBook(self.path)
        try:
            self.assertEqual(reopened.summary().income_cents, 9999)
            self.assertEqual(len(reopened.list_transactions()), 1)
        finally:
            reopened.close()

    def test_invalid_operations_are_not_saved(self):
        valid = dict(occurred_on="01.11.2026", kind=INCOME, category="Зарплата", amount="100", note="")
        for changes in (
            {"occurred_on": "31.02.2026"}, {"kind": "Перевод"}, {"category": "  "},
            {"category": "a" * 51}, {"amount": "-1"}, {"amount": "1.001"},
            {"note": "a" * 201}, {"note": None},
        ):
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    self.book.add_transaction(**(valid | changes))
                self.assertEqual(self.book.list_transactions(), [])

    def test_category_and_note_length_boundaries(self):
        self.book.add_transaction("01.11.2026", INCOME, "a" * 50, "1", "b" * 200)
        self.assertEqual(len(self.book.list_transactions()), 1)

    def test_custom_category_and_sql_characters_are_saved_as_text(self):
        category = "Учёба '); DROP TABLE transactions; --"
        self.book.add_transaction("01.11.2026", EXPENSE, category, "100", "Курс 'Python'")
        self.add_income("200")
        self.assertEqual(self.book.list_transactions()[1].category, category)
        self.assertEqual(self.book.summary().balance_cents, 10000)

    def test_invalid_filter_rejected(self):
        self.add_income()
        with self.assertRaises(ValueError):
            self.book.list_transactions("2026-99")
        with self.assertRaises(ValueError):
            self.book.summary("2026-99")
        self.assertEqual(len(self.book.list_transactions()), 1)


if __name__ == "__main__":
    unittest.main()
