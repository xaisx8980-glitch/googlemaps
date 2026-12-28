"""Робота з локальною базою SQLite.

Усі дані зберігаються у файлі ``data/statistics.db`` поруч із застосунком.
Шлях можна перевизначити змінною середовища ``GBP_DB_PATH`` (корисно для
тестів або резервних копій).
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Mapping, Sequence

from logic import (
    MONTHS_UK,
    Metric,
    ValidationError,
    month_number_from_any,
    normalize_company_name,
    normalize_note,
    normalize_photo_views,
    parse_nonnegative_int,
    parse_year,
)

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "statistics.db"
DB_PATH = Path(os.environ.get("GBP_DB_PATH", str(DEFAULT_DB_PATH))).expanduser()

DEFAULT_COMPANIES: tuple[str, ...] = (
    "OSK Aurinko Praga",
    "OSK Aurinko Moto",
    "OSK Aurinko",
)

_DEFAULT_INTERACTIONS_2026: dict[str, dict[str, list[int | None]]] = {
    "OSK Aurinko Praga": {
        "calls": [None, None, 21, 22, 40, 36, 31, 35, 58, 25, 13, 9],
        "routes": [None, None, 41, 41, 60, 79, 72, 75, 81, 76, 59, 68],
        "website": [None, None, 43, 41, 62, 59, 66, 73, 73, 44, 26, 35],
    },
    "OSK Aurinko Moto": {
        "calls": [None, None, None, None, None, None, None, 0, 0, 0, 0, 0],
        "routes": [None, None, None, None, None, None, None, 47, 25, 81, 82, 15],
        "website": [None, None, None, None, None, None, None, 0, 1, 0, 0, 1],
    },
    "OSK Aurinko": {
        "calls": [None, None, 25, 38, 32, 37, 81, 49, 50, 26, 32, 8],
        "routes": [None, None, 42, 60, 92, 80, 81, 71, 68, 86, 88, 58],
        "website": [None, None, 84, 61, 77, 67, 117, 115, 95, 67, 50, 22],
    },
}

_DEFAULT_PHOTO_NOTES_2026: dict[str, dict[int, str]] = {
    "OSK Aurinko Praga": {1: "нові фото поки не дивилися"},
    "OSK Aurinko": {1: "нові фото поки не дивилися"},
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS app_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL COLLATE NOCASE UNIQUE
        CHECK (length(trim(name)) > 0),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    year INTEGER NOT NULL CHECK (year BETWEEN 2000 AND 2100),
    month INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    calls INTEGER CHECK (calls IS NULL OR calls >= 0),
    routes INTEGER CHECK (routes IS NULL OR routes >= 0),
    website INTEGER CHECK (website IS NULL OR website >= 0),
    photo_views TEXT,
    note TEXT,
    updated_at TEXT NOT NULL,
    UNIQUE (company_id, year, month)
);

CREATE INDEX IF NOT EXISTS idx_metrics_company_year
    ON metrics (company_id, year, month);
"""

_UPSERT_SQL = """
INSERT INTO metrics (
    company_id, year, month, calls, routes, website,
    photo_views, note, updated_at
)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(company_id, year, month) DO UPDATE SET
    calls = excluded.calls,
    routes = excluded.routes,
    website = excluded.website,
    photo_views = excluded.photo_views,
    note = excluded.note,
    updated_at = excluded.updated_at
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    """Відкриває з'єднання, вмикає зовнішні ключі й керує транзакцією."""

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Створює структуру БД і один раз заповнює її початковими даними."""

    with connection() as conn:
        conn.executescript(_SCHEMA)

        seeded = conn.execute(
            "SELECT value FROM app_meta WHERE key = 'seeded'"
        ).fetchone()
        if seeded is not None:
            return

        companies_count = conn.execute(
            "SELECT COUNT(*) AS amount FROM companies"
        ).fetchone()["amount"]
        if companies_count == 0:
            _seed_database(conn)

        conn.execute(
            "INSERT OR REPLACE INTO app_meta (key, value) VALUES ('seeded', '1')"
        )


def _seed_database(conn: sqlite3.Connection) -> None:
    """Заповнює нову базу трьома компаніями та даними за 2026 рік."""

    now = _now()
    for name in DEFAULT_COMPANIES:
        conn.execute(
            "INSERT INTO companies (name, created_at) VALUES (?, ?)",
            (name, now),
        )

    company_ids = {
        row["name"]: row["id"]
        for row in conn.execute("SELECT id, name FROM companies").fetchall()
    }

    for name in DEFAULT_COMPANIES:
        company_id = company_ids[name]
        metrics = _DEFAULT_INTERACTIONS_2026[name]
        photo_notes = _DEFAULT_PHOTO_NOTES_2026.get(name, {})

        for index, month_name in enumerate(MONTHS_UK):
            month = index + 1
            conn.execute(
                _UPSERT_SQL,
                (
                    company_id,
                    2026,
                    month,
                    metrics["calls"][index],
                    metrics["routes"][index],
                    metrics["website"][index],
                    photo_notes.get(month),
                    None,
                    now,
                ),
            )


def _validate_company_name(name: Any) -> str:
    return normalize_company_name(name)


def _company_exists(conn: sqlite3.Connection, company_id: int) -> bool:
    row = conn.execute(
        "SELECT 1 FROM companies WHERE id = ?", (company_id,)
    ).fetchone()
    return row is not None


def list_companies() -> list[dict[str, Any]]:
    """Повертає компанії в порядку створення разом із кількістю записів."""

    with connection() as conn:
        rows = conn.execute(
            """
            SELECT
                c.id,
                c.name,
                c.created_at,
                COUNT(m.id) AS months_count,
                COUNT(DISTINCT m.year) AS years_count
            FROM companies AS c
            LEFT JOIN metrics AS m ON m.company_id = c.id
            GROUP BY c.id
            ORDER BY c.id
            """
        ).fetchall()
    return [dict(row) for row in rows]


def get_company(company_id: int) -> dict[str, Any] | None:
    with connection() as conn:
        row = conn.execute(
            """
            SELECT
                c.id,
                c.name,
                c.created_at,
                COUNT(m.id) AS months_count,
                COUNT(DISTINCT m.year) AS years_count
            FROM companies AS c
            LEFT JOIN metrics AS m ON m.company_id = c.id
            WHERE c.id = ?
            GROUP BY c.id
            """,
            (company_id,),
        ).fetchone()
    return dict(row) if row is not None else None


def add_company(name: str) -> int:
    clean = _validate_company_name(name)
    with connection() as conn:
        duplicate = conn.execute(
            "SELECT id FROM companies WHERE name = ? COLLATE NOCASE",
            (clean,),
        ).fetchone()
        if duplicate is not None:
            raise ValidationError("Компанія з такою назвою вже існує.")
        try:
            cursor = conn.execute(
                "INSERT INTO companies (name, created_at) VALUES (?, ?)",
                (clean, _now()),
            )
        except sqlite3.IntegrityError as exc:
            raise ValidationError("Компанія з такою назвою вже існує.") from exc
        return int(cursor.lastrowid)


def update_company(company_id: int, name: str) -> None:
    clean = _validate_company_name(name)
    with connection() as conn:
        if not _company_exists(conn, company_id):
            raise ValidationError("Компанію не знайдено.")
        duplicate = conn.execute(
            """
            SELECT id FROM companies
            WHERE name = ? COLLATE NOCASE AND id <> ?
            """,
            (clean, company_id),
        ).fetchone()
        if duplicate is not None:
            raise ValidationError("Компанія з такою назвою вже існує.")
        try:
            conn.execute(
                "UPDATE companies SET name = ? WHERE id = ?",
                (clean, company_id),
            )
        except sqlite3.IntegrityError as exc:
            raise ValidationError("Компанія з такою назвою вже існує.") from exc


def delete_company(company_id: int) -> str:
    """Видаляє компанію разом з усіма її показниками.

    Останню компанію видаляти не дозволено, щоб застосунок завжди мав
    робочий контекст для перегляду статистики.
    """

    with connection() as conn:
        company = conn.execute(
            "SELECT name FROM companies WHERE id = ?", (company_id,)
        ).fetchone()
        if company is None:
            raise ValidationError("Компанію не знайдено.")
        count = conn.execute("SELECT COUNT(*) AS amount FROM companies").fetchone()["amount"]
        if count <= 1:
            raise ValidationError(
                "Не можна видалити останню компанію. Спочатку додайте іншу."
            )
        conn.execute("DELETE FROM companies WHERE id = ?", (company_id,))
        return str(company["name"])


def list_years(company_id: int | None = None) -> list[int]:
    """Роки, для яких є записи (загалом або для однієї компанії)."""

    with connection() as conn:
        if company_id is None:
            rows = conn.execute(
                "SELECT DISTINCT year FROM metrics ORDER BY year"
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT DISTINCT year FROM metrics
                WHERE company_id = ? ORDER BY year
                """,
                (company_id,),
            ).fetchall()
    return [int(row["year"]) for row in rows]


def _validate_metric_payload(
    year: Any,
    month: Any,
    calls: Any,
    routes: Any,
    website: Any,
    photo_views: Any,
    note: Any,
) -> tuple[int, int, int | None, int | None, int | None, int | str | None, str | None]:
    clean_year = parse_year(year)
    clean_month = month_number_from_any(month)
    if clean_month is None:
        raise ValidationError("Місяць: оберіть коректний місяць із переліку.")

    return (
        clean_year,
        clean_month,
        parse_nonnegative_int(calls, "Нажали подзвонити"),
        parse_nonnegative_int(routes, "Побудували маршрут"),
        parse_nonnegative_int(website, "Перейшли на сайт"),
        normalize_photo_views(photo_views),
        normalize_note(note),
    )


def upsert_metric(
    company_id: int,
    year: int,
    month: int,
    calls: int | None = None,
    routes: int | None = None,
    website: int | None = None,
    photo_views: int | str | None = None,
    note: str | None = None,
) -> None:
    """Створює або повністю оновлює показники за один місяць."""

    values = _validate_metric_payload(
        year, month, calls, routes, website, photo_views, note
    )
    clean_year, clean_month, clean_calls, clean_routes, clean_website, clean_photo, clean_note = values

    with connection() as conn:
        if not _company_exists(conn, company_id):
            raise ValidationError("Обрана компанія не існує.")
        conn.execute(
            _UPSERT_SQL,
            (
                company_id,
                clean_year,
                clean_month,
                clean_calls,
                clean_routes,
                clean_website,
                clean_photo,
                clean_note,
                _now(),
            ),
        )


def upsert_many_metrics(rows: Sequence[Mapping[str, Any]]) -> int:
    """Атомарно зберігає багато місяців.

    Кожен елемент має містити company_id, year, month і, за бажанням,
    calls, routes, website, photo_views, note. Якщо хоч один рядок
    некоректний, не зберігається жоден.
    """

    prepared: list[tuple[Any, ...]] = []
    now = _now()

    for index, row in enumerate(rows, start=1):
        try:
            company_id = row["company_id"]
        except (KeyError, TypeError) as exc:
            raise ValidationError(f"Рядок {index}: не вказано компанію.") from exc

        try:
            values = _validate_metric_payload(
                row.get("year"),
                row.get("month"),
                row.get("calls"),
                row.get("routes"),
                row.get("website"),
                row.get("photo_views"),
                row.get("note"),
            )
        except ValidationError as exc:
            raise ValidationError(f"Рядок {index}: {exc}") from exc

        year, month, calls, routes, website, photo_views, note = values
        prepared.append(
            (
                company_id,
                year,
                month,
                calls,
                routes,
                website,
                photo_views,
                note,
                now,
            )
        )

    with connection() as conn:
        company_ids = {row[0] for row in prepared}
        if company_ids:
            placeholders = ",".join("?" for _ in company_ids)
            existing = {
                row["id"]
                for row in conn.execute(
                    f"SELECT id FROM companies WHERE id IN ({placeholders})",
                    tuple(company_ids),
                ).fetchall()
            }
            missing = company_ids - existing
            if missing:
                raise ValidationError("Обрана компанія не існує.")
            conn.executemany(_UPSERT_SQL, prepared)
    return len(prepared)


def import_metric_rows(
    rows: Sequence[Mapping[str, Any]],
    create_missing_companies: bool = False,
) -> tuple[int, int]:
    """Імпортує рядки з назвами компаній в одній транзакції.

    Повертає (кількість збережених рядків, кількість створених компаній).
    Якщо стається будь-яка помилка, база не змінюється.
    """

    now = _now()
    saved = 0
    created = 0

    with connection() as conn:
        existing: dict[str, int] = {
            str(row["name"]).casefold(): int(row["id"])
            for row in conn.execute("SELECT id, name FROM companies").fetchall()
        }

        for index, row in enumerate(rows, start=1):
            try:
                name = _validate_company_name(row.get("company_name"))
            except ValidationError as exc:
                raise ValidationError(f"Рядок {index}: {exc}") from exc

            company_id = existing.get(name.casefold())
            if company_id is None:
                if not create_missing_companies:
                    raise ValidationError(
                        f"Рядок {index}: компанії «{name}» немає в базі."
                    )
                cursor = conn.execute(
                    "INSERT INTO companies (name, created_at) VALUES (?, ?)",
                    (name, now),
                )
                company_id = int(cursor.lastrowid)
                existing[name.casefold()] = company_id
                created += 1

            try:
                values = _validate_metric_payload(
                    row.get("year"),
                    row.get("month"),
                    row.get("calls"),
                    row.get("routes"),
                    row.get("website"),
                    row.get("photo_views"),
                    row.get("note"),
                )
            except ValidationError as exc:
                raise ValidationError(f"Рядок {index}: {exc}") from exc

            year, month, calls, routes, website, photo_views, note = values
            conn.execute(
                _UPSERT_SQL,
                (
                    company_id,
                    year,
                    month,
                    calls,
                    routes,
                    website,
                    photo_views,
                    note,
                    now,
                ),
            )
            saved += 1

    return saved, created


def _row_to_metric(row: sqlite3.Row) -> dict[str, Any]:
    """Перетворює рядок metrics на словник із нормалізованими значеннями."""

    keys = set(row.keys())
    return {
        "year": row["year"] if "year" in keys else None,
        "month": row["month"] if "month" in keys else None,
        "calls": row["calls"] if "calls" in keys else None,
        "routes": row["routes"] if "routes" in keys else None,
        "website": row["website"] if "website" in keys else None,
        "photo_views": normalize_photo_views(row["photo_views"])
        if "photo_views" in keys
        else None,
        "note": normalize_note(row["note"]) if "note" in keys else None,
        "updated_at": row["updated_at"] if "updated_at" in keys else None,
    }


def fetch_metric(company_id: int, year: int, month: int) -> dict[str, Any] | None:
    """Повертає показники за місяць або None, якщо рядка ще немає."""

    with connection() as conn:
        row = conn.execute(
            """
            SELECT year, month, calls, routes, website, photo_views, note, updated_at
            FROM metrics
            WHERE company_id = ? AND year = ? AND month = ?
            """,
            (company_id, year, month),
        ).fetchone()
    return _row_to_metric(row) if row is not None else None


def fetch_year_metrics(company_id: int, year: int) -> dict[int, dict[str, Any]]:
    """Показники компанії за рік у вигляді словника {номер місяця: дані}."""

    with connection() as conn:
        rows = conn.execute(
            """
            SELECT year, month, calls, routes, website, photo_views, note, updated_at
            FROM metrics
            WHERE company_id = ? AND year = ?
            ORDER BY month
            """,
            (company_id, year),
        ).fetchall()
    return {int(row["month"]): _row_to_metric(row) for row in rows}


def fetch_export_rows(
    company_id: int | None = None,
    year: int | None = None,
) -> list[dict[str, Any]]:
    """Рядки для експорту/імпорту з назвою компанії, відсортовані за порядком."""

    conditions: list[str] = []
    params: list[Any] = []
    if company_id is not None:
        conditions.append("m.company_id = ?")
        params.append(company_id)
    if year is not None:
        conditions.append("m.year = ?")
        params.append(year)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    with connection() as conn:
        rows = conn.execute(
            f"""
            SELECT
                m.company_id,
                c.name AS company_name,
                m.year,
                m.month,
                m.calls,
                m.routes,
                m.website,
                m.photo_views,
                m.note,
                m.updated_at
            FROM metrics AS m
            JOIN companies AS c ON c.id = m.company_id
            {where}
            ORDER BY c.id, m.year, m.month
            """,
            tuple(params),
        ).fetchall()
    return [
        {
            "company_id": int(row["company_id"]),
            "company_name": row["company_name"],
            **_row_to_metric(row),
        }
        for row in rows
    ]


def fetch_company_metrics(company_id: int) -> list[dict[str, Any]]:
    """Усі показники компанії (для зведень та перевірок)."""

    with connection() as conn:
        rows = conn.execute(
            """
            SELECT year, month, calls, routes, website, photo_views, note, updated_at
            FROM metrics
            WHERE company_id = ?
            ORDER BY year, month
            """,
            (company_id,),
        ).fetchall()
    return [_row_to_metric(row) for row in rows]


def get_year_revision(company_id: int, year: int) -> str:
    """Мітка останньої зміни року — для скидання стану редактора таблиць."""

    with connection() as conn:
        row = conn.execute(
            """
            SELECT MAX(updated_at) AS revision
            FROM metrics WHERE company_id = ? AND year = ?
            """,
            (company_id, year),
        ).fetchone()
    return str(row["revision"] or "")


def metric_object(row: Mapping[str, Any] | None) -> Metric:
    """Зручний перехід від словника БД до доменного Metric."""

    if not row:
        return Metric()
    return Metric(
        calls=row.get("calls"),
        routes=row.get("routes"),
        website=row.get("website"),
        photo_views=normalize_photo_views(row.get("photo_views")),
        note=normalize_note(row.get("note")),
    )
