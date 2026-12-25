"""Интерфейс tkinter. Расчёты и хранение находятся в finance.core."""

from datetime import date
from pathlib import Path
import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from finance.core import EXPENSE, INCOME, KINDS, FinanceBook, format_money, validate_month


CATEGORIES = {
    INCOME: ("Зарплата", "Подработка", "Подарки", "Проценты", "Другое"),
    EXPENSE: ("Продукты", "Транспорт", "Жильё", "Здоровье", "Развлечения", "Другое"),
}


class FinanceApp(tk.Tk):
    def __init__(self, book: FinanceBook, database: Path):
        super().__init__()
        self.book = book
        self.title("Личные финансыssssssssssssssssssssssssssssssssss —-- практическая работа №3")
        self.geometry("1180x730")
        self.minsize(1050, 650)
        self.configure(background="#f3f5f8")
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.kind = tk.StringVar(value=EXPENSE)
        self.operation_date = tk.StringVar(value=date.today().strftime("%d.%m.%Y"))
        self.category = tk.StringVar(value=CATEGORIES[EXPENSE][0])
        self.amount = tk.StringVar()
        self.note = tk.StringVar()
        self.period = tk.StringVar(value="Все операции")
        self.status = tk.StringVar(value="Добавьте первую операцию — данные сохраняются автоматически.")
        self.income_text = tk.StringVar()
        self.expense_text = tk.StringVar()
        self.balance_text = tk.StringVar()
        self.count_text = tk.StringVar()
        self._set_styles()
        self._build(database)
        self.refresh()

    def _set_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#f3f5f8")
        style.configure("TLabel", background="#f3f5f8", foreground="#263247", font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 24, "bold"))
        style.configure("Muted.TLabel", foreground="#64748b", font=("Segoe UI", 10))
        style.configure("Heading.TLabel", font=("Segoe UI", 13, "bold"))
        style.configure("Card.TFrame", background="white")
        style.configure("Card.TLabel", background="white", foreground="#64748b")
        style.configure("Income.TLabel", background="white", foreground="#138157", font=("Segoe UI", 20, "bold"))
        style.configure("Expense.TLabel", background="white", foreground="#c34b4b", font=("Segoe UI", 20, "bold"))
        style.configure("Balance.TLabel", background="white", foreground="#294fa3", font=("Segoe UI", 20, "bold"))
        style.configure("TButton", padding=(12, 8), font=("Segoe UI", 10))
        style.configure("Accent.TButton", background="#315cc6", foreground="white")
        style.map("Accent.TButton", background=[("active", "#254aa5")])
        style.configure("TEntry", padding=6, font=("Segoe UI", 10))
        style.configure("TCombobox", padding=6, font=("Segoe UI", 10))
        style.configure("Treeview", rowheight=32, font=("Segoe UI", 10), background="white", fieldbackground="white")
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"), padding=(8, 9))

    def _build(self, database):
        outer = ttk.Frame(self, padding=24)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Личные финансы", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Учитывайте доходы и расходы и следите за остатком средств.", style="Muted.TLabel").pack(anchor="w", pady=(4, 20))
        cards = ttk.Frame(outer)
        cards.pack(fill="x")
        for index, (title, variable, style_name) in enumerate((
            ("Доходы за выбранный период", self.income_text, "Income.TLabel"),
            ("Расходы за выбранный период", self.expense_text, "Expense.TLabel"),
            ("Баланс за выбранный период", self.balance_text, "Balance.TLabel"),
        )):
            cards.columnconfigure(index, weight=1, uniform="cards")
            card = ttk.Frame(cards, style="Card.TFrame", padding=16)
            card.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else 12, 0))
            ttk.Label(card, text=title, style="Card.TLabel").pack(anchor="w")
            ttk.Label(card, textvariable=variable, style=style_name).pack(anchor="w", pady=(8, 0))

        content = ttk.Frame(outer)
        content.pack(fill="both", expand=True, pady=(24, 16))
        form = ttk.Frame(content, width=260)
        form.pack(side="left", fill="y", padx=(0, 24))
        ttk.Label(form, text="Новая операция", style="Heading.TLabel").pack(anchor="w", pady=(0, 12))
        kind_box = ttk.Combobox(form, textvariable=self.kind, values=KINDS, state="readonly", width=25)
        self._field(form, "Тип", kind_box)
        kind_box.bind("<<ComboboxSelected>>", self._change_kind)
        self._field(form, "Дата · ДД.ММ.ГГГГ", ttk.Entry(form, textvariable=self.operation_date))
        self.category_box = ttk.Combobox(form, textvariable=self.category, values=CATEGORIES[EXPENSE])
        self._field(form, "Категория · можно ввести свою", self.category_box)
        self._field(form, "Сумма, ₽ · например 1500,50", ttk.Entry(form, textvariable=self.amount))
        self._field(form, "Комментарий · необязательно", ttk.Entry(form, textvariable=self.note))
        ttk.Button(form, text="Добавить операцию", style="Accent.TButton", command=self.add).pack(fill="x", pady=(8, 0))

        history = ttk.Frame(content)
        history.pack(side="left", fill="both", expand=True)
        ttk.Label(history, text="История операций", style="Heading.TLabel").pack(anchor="w")
        filters = ttk.Frame(history)
        filters.pack(fill="x", pady=(12, 12))
        ttk.Label(filters, text="Период:").pack(side="left", padx=(0, 8))
        self.period_box = ttk.Combobox(filters, textvariable=self.period, width=18)
        self.period_box.pack(side="left")
        self.period_box.bind("<<ComboboxSelected>>", lambda _event: self.apply_filter())
        self.period_box.bind("<Return>", lambda _event: self.apply_filter())
        ttk.Button(filters, text="Показать", command=self.apply_filter).pack(side="left", padx=8)
        ttk.Label(history, text="Выберите месяц из списка или введите ГГГГ-ММ.", style="Muted.TLabel").pack(anchor="w", pady=(0, 8))
        table_frame = ttk.Frame(history)
        table_frame.pack(fill="both", expand=True)
        columns = ("date", "kind", "category", "amount", "note")
        self.table = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        for name, title, width in zip(columns, ("Дата", "Тип", "Категория", "Сумма, ₽", "Комментарий"), (95, 70, 120, 115, 180)):
            self.table.heading(name, text=title)
            self.table.column(name, width=width, minwidth=65, anchor="e" if name == "amount" else "w", stretch=name in ("category", "note"))
        scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.table.pack(fill="both", expand=True)
        self.table.tag_configure(INCOME, foreground="#138157")
        self.table.tag_configure(EXPENSE, foreground="#a83e3e")
        actions = ttk.Frame(history)
        actions.pack(fill="x", pady=(10, 0))
        ttk.Label(actions, textvariable=self.count_text, style="Muted.TLabel").pack(side="left")
        ttk.Button(actions, text="Удалить выбранную", command=self.delete).pack(side="right")
        ttk.Label(outer, textvariable=self.status, style="Muted.TLabel", wraplength=1050).pack(anchor="w")
        ttk.Label(outer, text=f"Файл данных: {database}", style="Muted.TLabel", wraplength=1050).pack(anchor="w", pady=(6, 0))

    @staticmethod
    def _field(parent, title, widget):
        ttk.Label(parent, text=title).pack(anchor="w", pady=(0, 4))
        widget.pack(fill="x", pady=(0, 12))

    def _change_kind(self, _event=None):
        categories = CATEGORIES[self.kind.get()]
        self.category_box.configure(values=categories)
        self.category.set(categories[0])

    def _month(self):
        value = self.period.get().strip()
        return validate_month(None if value == "Все операции" else value)

    def refresh(self):
        month = self._month()
        transactions = self.book.list_transactions(month)
        totals = self.book.summary(month)
        items = self.table.get_children()
        if items:
            self.table.delete(*items)
        for transaction in transactions:
            self.table.insert("", "end", iid=str(transaction.id), values=(
                transaction.date.strftime("%d.%m.%Y"), transaction.kind,
                transaction.category, format_money(transaction.amount_cents), transaction.note,
            ), tags=(transaction.kind,))
        self.income_text.set(format_money(totals.income_cents))
        self.expense_text.set(format_money(totals.expense_cents))
        self.balance_text.set(format_money(totals.balance_cents))
        self.count_text.set(f"Операций: {len(transactions)}")
        months = {t.date.strftime("%Y-%m") for t in self.book.list_transactions()}
        months.add(date.today().strftime("%Y-%m"))
        self.period_box.configure(values=("Все операции", *sorted(months, reverse=True)))

    def apply_filter(self):
        try:
            self.refresh()
            self.status.set(f"Показан период: {self.period.get().strip()}.")
        except ValueError as exc:
            messagebox.showerror("Проверьте период", str(exc), parent=self)
        except sqlite3.Error:
            messagebox.showerror("Ошибка чтения", "Не удалось прочитать данные из базы.", parent=self)

    def add(self):
        try:
            # Ошибочный фильтр не должен мешать пониманию результата сохранения.
            month = self._month()
            transaction_id = self.book.add_transaction(
                self.operation_date.get(), self.kind.get(), self.category.get(),
                self.amount.get(), self.note.get(),
            )
        except ValueError as exc:
            messagebox.showerror("Проверьте данные", str(exc), parent=self)
            return
        except sqlite3.Error:
            messagebox.showerror("Ошибка сохранения", "Не удалось сохранить операцию. Проверьте доступ к файлу данных.", parent=self)
            return
        self.amount.set("")
        self.note.set("")
        self.apply_filter()
        if self.table.exists(str(transaction_id)):
            self.table.selection_set(str(transaction_id))
            self.table.see(str(transaction_id))
            self.status.set("Операция сохранена.")
        else:
            self.status.set(f"Операция сохранена, но находится вне периода {month}. Выберите «Все операции».")

    def delete(self):
        selected = self.table.selection()
        if not selected:
            messagebox.showinfo("Удаление", "Сначала выберите операцию в таблице.", parent=self)
            return
        if not messagebox.askyesno("Удаление операции", "Удалить выбранную операцию? Это действие нельзя отменить.", parent=self):
            return
        try:
            self.book.delete_transaction(int(selected[0]))
            self.refresh()
            self.status.set("Операция удалена. Итоги пересчитаны.")
        except (ValueError, sqlite3.Error) as exc:
            messagebox.showerror("Ошибка удаления", str(exc), parent=self)
