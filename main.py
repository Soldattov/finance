"""Запуск: python main.py [--db путь_к_базе.db]."""

import argparse
from pathlib import Path
import sqlite3
import sys

from finance.core import FinanceBook


def default_database_path() -> Path:
    """База в каталоге проекта независимо от текущей рабочей директории."""
    return Path(__file__).resolve().parent / "data" / "finance.db"


def main() -> int:
    parser = argparse.ArgumentParser(description="Калькулятор личных средств на tkinter")
    parser.add_argument("--db", type=Path, default=default_database_path(), help="путь к SQLite-базе данных")
    args = parser.parse_args()
    try:
        import tkinter as tk
        from finance.gui import FinanceApp
    except ImportError:
        print("Не установлен tkinter. В Ubuntu/Debian: sudo apt install python3-tk", file=sys.stderr)
        return 1
    book = None
    try:
        database = args.db.expanduser().resolve()
        database.parent.mkdir(parents=True, exist_ok=True)
        book = FinanceBook(database)
        app = FinanceApp(book, database)
        app.mainloop()
    except (OSError, sqlite3.Error) as exc:
        print(f"Не удалось открыть файл данных: {exc}", file=sys.stderr)
        return 1
    except tk.TclError as exc:
        print(f"Не удалось открыть графическое окно: {exc}\nДля запуска нужен графический сеанс Windows или Linux.", file=sys.stderr)
        return 1
    finally:
        if book is not None:
            book.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
