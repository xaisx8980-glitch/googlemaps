"""Доменна логіка застосунку «Статистика Google Business Profile».

Модуль не залежить від Streamlit і SQLite: його легко тестувати окремо.
Тут зберігаються назви місяців, правила нормалізації значень та
розрахунок порівняння двох періодів.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from numbers import Integral, Real
from typing import Any

import pandas as pd

YEAR_MIN = 2000
YEAR_MAX = 2100

MONTHS_UK: tuple[str, ...] = (
    "Січень",
    "Лютий",
    "Березень",
    "Квітень",
    "Травень",
    "Червень",
    "Липень",
    "Серпень",
    "Вересень",
    "Жовтень",
    "Листопад",
    "Грудень",
)

MONTHS_SHORT_UK: tuple[str, ...] = (
    "Січ",
    "Лют",
    "Бер",
    "Кві",
    "Тра",
    "Чер",
    "Лип",
    "Сер",
    "Вер",
    "Жов",
    "Лис",
    "Гру",
)

MONTH_NAMES_BY_NUMBER = {number: name for number, name in enumerate(MONTHS_UK, start=1)}
MONTH_NUMBERS_BY_NAME = {
    **{name.casefold(): number for number, name in enumerate(MONTHS_UK, start=1)},
    **{name.casefold(): number for number, name in enumerate(MONTHS_SHORT_UK, start=1)},
}

_SPACE_RE = re.compile(r"[\s\u00a0\u202f]+")
_UNSIGNED_INT_RE = re.compile(r"\+?\d+")
_INTEGER_FLOAT_RE = re.compile(r"\+?\d+\.0+")
_SIGNED_INT_RE = re.compile(r"[+-]?\d+")


class ValidationError(ValueError):
    """Помилка перевірки даних, придатна для показу користувачу."""


def is_missing(value: Any) -> bool:
    """True для None, NaN, pd.NA, NaT тощо."""

    if value is None:
        return True
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        # Наприклад, якщо прийшов масив — він не є відсутнім значенням.
        return False


def _compact_number(text: str) -> str:
    return _SPACE_RE.sub("", text)


def _clean_field_prefix(field_label: str | None) -> str:
    return f"{field_label}: " if field_label else ""


def parse_nonnegative_int(value: Any, field_label: str | None = None) -> int | None:
    """Перетворює значення на ціле число >= 0 або None.

    Порожнє значення означає «немає даних» (NULL). Від'ємні значення,
    дроби та довільний текст відхиляються зі зрозумілою помилкою.
    """

    if is_missing(value):
        return None

    prefix = _clean_field_prefix(field_label)

    if isinstance(value, bool):
        raise ValidationError(f"{prefix}очікується ціле число ≥ 0.")

    if isinstance(value, Integral):
        number = int(value)
        if number < 0:
            raise ValidationError(f"{prefix}значення не може бути від'ємним.")
        return number

    if isinstance(value, Real):
        numeric = float(value)
        if not math.isfinite(numeric):
            raise ValidationError(f"{prefix}очікується скінченне ціле число ≥ 0.")
        if not numeric.is_integer():
            raise ValidationError(f"{prefix}очікується ціле число, без дробової частини.")
        number = int(numeric)
        if number < 0:
            raise ValidationError(f"{prefix}значення не може бути від'ємним.")
        return number

    text = str(value).strip()
    if not text:
        return None
    compact = _compact_number(text)

    if _UNSIGNED_INT_RE.fullmatch(compact) or _INTEGER_FLOAT_RE.fullmatch(compact):
        return int(compact.split(".", 1)[0])

    if _SIGNED_INT_RE.fullmatch(compact) and int(compact) < 0:
        raise ValidationError(f"{prefix}значення не може бути від'ємним.")

    raise ValidationError(f"{prefix}очікується ціле число ≥ 0 (або порожнє поле).")


def parse_year(value: Any) -> int:
    """Перевіряє та повертає рік у межах 2000–2100."""

    if is_missing(value) or (isinstance(value, str) and not value.strip()):
        raise ValidationError("Рік: оберіть рік.")
    number = parse_nonnegative_int(value, "Рік")
    if number is None or not YEAR_MIN <= number <= YEAR_MAX:
        raise ValidationError(f"Рік має бути цілим числом від {YEAR_MIN} до {YEAR_MAX}.")
    return number


def month_number_from_any(value: Any) -> int | None:
    """Повертає номер місяця (1–12) з числа або української назви."""

    if is_missing(value):
        return None
    if isinstance(value, bool):
        return None

    if isinstance(value, Integral):
        month = int(value)
    elif isinstance(value, Real):
        numeric = float(value)
        if not numeric.is_integer():
            return None
        month = int(numeric)
    else:
        text = str(value).strip()
        if not text:
            return None
        if re.fullmatch(r"\d{1,2}", text):
            month = int(text)
        else:
            month = MONTH_NUMBERS_BY_NAME.get(text.casefold(), 0)

    return month if 1 <= month <= 12 else None


def normalize_photo_views(value: Any) -> int | str | None:
    """Нормалізує «Перегляди фото»: число -> int, текст -> примітка.

    Числові рядки на кшталт "120" або "1 234" перетворюються на int.
    Будь-який інший непорожній текст зберігається як примітка та не
    використовується в числових розрахунках.
    """

    if is_missing(value):
        return None
    if isinstance(value, bool):
        raise ValidationError("Перегляди фото: очікується число або текстова примітка.")

    if isinstance(value, Integral):
        number = int(value)
        if number < 0:
            raise ValidationError("Перегляди фото: значення не може бути від'ємним.")
        return number

    if isinstance(value, Real):
        numeric = float(value)
        if not math.isfinite(numeric):
            return str(value).strip() or None
        if numeric.is_integer():
            if numeric < 0:
                raise ValidationError("Перегляди фото: значення не може бути від'ємним.")
            return int(numeric)
        # Дробове число для кількості переглядів не має сенсу. Зберігаємо
        # його як текстову примітку, щоб не зламати розрахунки.
        return str(value).strip() or None

    text = str(value).strip()
    if not text:
        return None
    compact = _compact_number(text)

    if _UNSIGNED_INT_RE.fullmatch(compact):
        return int(compact)
    if _SIGNED_INT_RE.fullmatch(compact) and int(compact) < 0:
        raise ValidationError("Перегляди фото: значення не може бути від'ємним.")
    return text


def normalize_note(value: Any) -> str | None:
    """Очищає коментар; порожній текст зберігається як NULL."""

    if is_missing(value):
        return None
    text = str(value).strip()
    return text or None


def normalize_company_name(value: Any) -> str:
    """Перевіряє назву компанії та прибирає зайві пробіли."""

    if not isinstance(value, str):
        raise ValidationError("Назва компанії має бути текстом.")
    clean = " ".join(value.split())
    if not clean:
        raise ValidationError("Вкажіть назву компанії.")
    if len(clean) > 120:
        raise ValidationError("Назва компанії не може бути довшою за 120 символів.")
    return clean


def photo_numeric(value: Any) -> int | None:
    """Повертає числові перегляди фото або None для примітки/NULL."""

    normalized = normalize_photo_views(value)
    return normalized if isinstance(normalized, int) else None


def format_int(value: int | None, empty: str = "—") -> str:
    if value is None:
        return empty
    return f"{int(value):,}".replace(",", "\u00a0")


def format_delta(value: int | None, empty: str = "—") -> str:
    if value is None:
        return empty
    if value == 0:
        return "0"
    sign = "+" if value > 0 else "−"
    return f"{sign}{format_int(abs(value))}"


def format_percent(value: float | None, empty: str = "—") -> str:
    if value is None:
        return empty
    if abs(value) < 0.05:
        return "0%"
    if abs(value - round(value)) < 0.05:
        formatted = f"{value:+.0f}%"
    else:
        formatted = f"{value:+.1f}".replace(".", ",") + "%"
    return "−" + formatted[1:] if formatted.startswith("-") else formatted


def display_photo(value: Any) -> str:
    normalized = normalize_photo_views(value)
    if normalized is None:
        return "—"
    if isinstance(normalized, int):
        return format_int(normalized)
    return normalized


@dataclass(frozen=True)
class Metric:
    """Показники компанії за один місяць."""

    calls: int | None = None
    routes: int | None = None
    website: int | None = None
    photo_views: int | str | None = None
    note: str | None = None

    @property
    def total_interactions(self) -> int | None:
        """Сума відомих взаємодій.

        NULL означає відсутність даних, тому не додається. Якщо невідомі
        всі три показники, повертаємо None, щоб відрізнити «немає даних»
        від справжнього нуля.
        """

        known = [value for value in (self.calls, self.routes, self.website) if value is not None]
        return sum(known) if known else None

    @property
    def photo_number(self) -> int | None:
        return self.photo_views if isinstance(self.photo_views, int) else None

    @property
    def has_text_photo_note(self) -> bool:
        return isinstance(self.photo_views, str)

    @property
    def has_any_data(self) -> bool:
        return any(
            value is not None
            for value in (self.calls, self.routes, self.website, self.photo_views, self.note)
        )


def metric_from_mapping(row: Any | None) -> Metric:
    """Створює Metric з sqlite3.Row або звичайного словника."""

    if row is None:
        return Metric()
    try:
        keys = set(row.keys())
    except AttributeError:
        keys = set(row) if hasattr(row, "__contains__") else set()

    def get(key: str) -> Any:
        if key not in keys:
            return None
        return row[key]  # type: ignore[index]

    return Metric(
        calls=get("calls"),
        routes=get("routes"),
        website=get("website"),
        photo_views=normalize_photo_views(get("photo_views")),
        note=normalize_note(get("note")),
    )


@dataclass(frozen=True)
class MetricComparison:
    """Результат порівняння однієї метрики між періодами А і Б."""

    key: str
    label: str
    a_display: str
    b_display: str
    a_numeric: int | None
    b_numeric: int | None
    delta: int | None
    percent: float | None
    direction: str

    @property
    def is_text_value(self) -> bool:
        return self.key == "photo" and (self.a_numeric is None or self.b_numeric is None)


@dataclass(frozen=True)
class ComparisonResult:
    """Повне порівняння періодів для однієї компанії."""

    rows: tuple[MetricComparison, ...]

    @property
    def total(self) -> MetricComparison:
        return self.rows[-1]

    @property
    def outcome(self) -> str:
        """Опис загальної зміни взаємодій.

        Значення: na (немає даних), both_zero, from_zero, flat, up, down.
        """

        total = self.total
        if total.a_numeric is None or total.b_numeric is None:
            return "na"
        if total.a_numeric == 0 and total.b_numeric == 0:
            return "both_zero"
        if total.a_numeric == 0:
            return "from_zero"
        if total.b_numeric == total.a_numeric:
            return "flat"
        return "up" if total.b_numeric > total.a_numeric else "down"


def _direction(delta: int | None) -> str:
    if delta is None:
        return "na"
    if delta > 0:
        return "up"
    if delta < 0:
        return "down"
    return "flat"


def _compare_numbers(
    key: str,
    label: str,
    a_value: int | None,
    b_value: int | None,
) -> MetricComparison:
    if a_value is None or b_value is None:
        delta: int | None = None
        percent: float | None = None
    else:
        delta = b_value - a_value
        percent = (delta / a_value * 100) if a_value > 0 else None

    return MetricComparison(
        key=key,
        label=label,
        a_display=format_int(a_value),
        b_display=format_int(b_value),
        a_numeric=a_value,
        b_numeric=b_value,
        delta=delta,
        percent=percent,
        direction=_direction(delta),
    )


def _compare_photo(a: Metric, b: Metric) -> MetricComparison:
    a_value = a.photo_views
    b_value = b.photo_views
    a_numeric = a_value if isinstance(a_value, int) else None
    b_numeric = b_value if isinstance(b_value, int) else None

    if a_numeric is not None and b_numeric is not None:
        delta: int | None = b_numeric - a_numeric
        percent: float | None = (delta / a_numeric * 100) if a_numeric > 0 else None
        direction = _direction(delta)
    else:
        delta = None
        percent = None
        direction = "na"

    return MetricComparison(
        key="photo",
        label="Перегляди фото",
        a_display=display_photo(a_value),
        b_display=display_photo(b_value),
        a_numeric=a_numeric,
        b_numeric=b_numeric,
        delta=delta,
        percent=percent,
        direction=direction,
    )


def compare_periods(a: Metric, b: Metric) -> ComparisonResult:
    """Порівнює період Б з базовим періодом А.

    Якщо базове значення NULL — різниця та відсоток не розраховуються.
    Якщо база дорівнює нулю — різниця показується, а відсоток дорівнює
    None (уникнення ділення на нуль).
    """

    rows = [
        _compare_numbers("calls", "Нажали подзвонити", a.calls, b.calls),
        _compare_numbers("routes", "Побудували маршрут", a.routes, b.routes),
        _compare_numbers("website", "Перейшли на сайт", a.website, b.website),
        _compare_photo(a, b),
        _compare_numbers("total", "Разом взаємодій", a.total_interactions, b.total_interactions),
    ]
    return ComparisonResult(rows=tuple(rows))


def period_label(year: int, month: int) -> str:
    """Наприклад: «Березень 2026»."""

    return f"{MONTH_NAMES_BY_NUMBER[month]} {year}"
