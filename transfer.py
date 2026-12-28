"""Експорт та імпорт статистики у CSV / Excel."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from numbers import Integral, Real
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from logic import (
    MONTHS_UK,
    ValidationError,
    is_missing,
    month_number_from_any,
    normalize_company_name,
    normalize_note,
    normalize_photo_views,
    parse_nonnegative_int,
    parse_year,
    photo_numeric,
)

EXPORT_COLUMNS: tuple[str, ...] = (
    "Компанія",
    "Рік",
    "Місяць",
    "Нажали подзвонити",
    "Побудували маршрут",
    "Перейшли на сайт",
    "Перегляди фото",
    "Коментар",
)

SUMMARY_COLUMNS: tuple[str, ...] = (
    "Компанія",
    "Рік",
    "Нажали подзвонити",
    "Побудували маршрут",
    "Перейшли на сайт",
    "Разом взаємодій",
    "Перегляди фото (число)",
    "Місяців із даними",
    "Текстових приміток до фото",
)

_NUMERIC_EXPORT_COLUMNS = (
    "Рік",
    "Нажали подзвонити",
    "Побудували маршрут",
    "Перейшли на сайт",
)

_NUMERIC_SUMMARY_COLUMNS = (
    "Рік",
    "Нажали подзвонити",
    "Побудували маршрут",
    "Перейшли на сайт",
    "Разом взаємодій",
    "Перегляди фото (число)",
    "Місяців із даними",
    "Текстових приміток до фото",
)

_IMPORT_HEADER_MAP = {" ".join(header.split()).casefold(): header for header in EXPORT_COLUMNS}


def build_export_dataframe(rows: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    """Готує таблицю для експорту з українськими назвами стовпців."""

    records: list[dict[str, Any]] = []
    for row in rows:
        month = int(row["month"])
        photo = normalize_photo_views(row.get("photo_views"))
        records.append(
            {
                "Компанія": row["company_name"],
                "Рік": int(row["year"]),
                "Місяць": MONTHS_UK[month - 1],
                "Нажали подзвонити": row.get("calls"),
                "Побудували маршрут": row.get("routes"),
                "Перейшли на сайт": row.get("website"),
                "Перегляди фото": photo,
                "Коментар": row.get("note") or "",
            }
        )

    df = pd.DataFrame(records, columns=list(EXPORT_COLUMNS))
    for column in _NUMERIC_EXPORT_COLUMNS:
        df[column] = df[column].astype("Int64")
    return df


def build_summary_dataframe(rows: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    """Зведення по компаніях і роках (суми та кількість місяців із даними)."""

    groups: dict[tuple[int, int], dict[str, Any]] = {}

    for row in rows:
        company_id = int(row.get("company_id", 0))
        year = int(row["year"])
        key = (company_id, year)
        entry = groups.get(key)
        if entry is None:
            entry = {
                "Компанія": row["company_name"],
                "Рік": year,
                "Нажали подзвонити": 0,
                "Побудували маршрут": 0,
                "Перейшли на сайт": 0,
                "Разом взаємодій": 0,
                "Перегляди фото (число)": 0,
                "Місяців із даними": 0,
                "Текстових приміток до фото": 0,
            }
            groups[key] = entry

        calls = int(row["calls"]) if row.get("calls") is not None else 0
        routes = int(row["routes"]) if row.get("routes") is not None else 0
        website = int(row["website"]) if row.get("website") is not None else 0
        photo = row.get("photo_views")

        entry["Нажали подзвонити"] += calls
        entry["Побудували маршрут"] += routes
        entry["Перейшли на сайт"] += website
        entry["Разом взаємодій"] += calls + routes + website

        numeric_photo = photo_numeric(photo)
        if numeric_photo is not None:
            entry["Перегляди фото (число)"] += numeric_photo
        elif isinstance(photo, str):
            entry["Текстових приміток до фото"] += 1

        has_data = any(
            row.get(field) is not None
            for field in ("calls", "routes", "website", "photo_views", "note")
        )
        if has_data:
            entry["Місяців із даними"] += 1

    records = [groups[key] for key in sorted(groups)]
    df = pd.DataFrame(records, columns=list(SUMMARY_COLUMNS))
    for column in _NUMERIC_SUMMARY_COLUMNS:
        df[column] = df[column].astype("Int64")
    return df


def make_csv_bytes(dataframe: pd.DataFrame) -> bytes:
    """CSV для Excel: UTF-8 із BOM і роздільником «;»."""

    text = dataframe.to_csv(
        sep=";",
        index=False,
        lineterminator="\n",
        na_rep="",
    )
    return text.encode("utf-8-sig")


def _excel_value(value: Any) -> Any:
    if is_missing(value):
        return None
    if isinstance(value, Integral):
        return int(value)
    if isinstance(value, Real):
        number = float(value)
        if number.is_integer():
            return int(number)
        return number
    return str(value)


_HEADER_FILL = PatternFill("solid", fgColor="1E3A5F")
_HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
_HEADER_ALIGNMENT = Alignment(horizontal="center", vertical="center", wrap_text=True)
_THIN_SIDE = Side(style="thin", color="D5DEE8")
_CELL_BORDER = Border(left=_THIN_SIDE, right=_THIN_SIDE, top=_THIN_SIDE, bottom=_THIN_SIDE)
_ALT_FILL = PatternFill("solid", fgColor="F3F6FA")


def _write_sheet(
    worksheet: Worksheet,
    dataframe: pd.DataFrame,
    columns: Sequence[str],
    widths: Mapping[str, int],
    number_formats: Mapping[str, str],
    wrap_columns: Iterable[str],
) -> None:
    headers = list(columns)
    wrap = set(wrap_columns)
    worksheet.sheet_view.showGridLines = False
    worksheet.freeze_panes = "A2"

    for column_index, header in enumerate(headers, start=1):
        cell = worksheet.cell(row=1, column=column_index, value=header)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = _HEADER_ALIGNMENT
        cell.border = _CELL_BORDER
        worksheet.column_dimensions[get_column_letter(column_index)].width = widths.get(header, 16)
    worksheet.row_dimensions[1].height = 32

    records = dataframe.to_dict(orient="records")
    for row_index, record in enumerate(records, start=2):
        for column_index, header in enumerate(headers, start=1):
            value = _excel_value(record.get(header))
            cell = worksheet.cell(row=row_index, column=column_index, value=value)
            cell.border = _CELL_BORDER
            if row_index % 2 == 1:
                cell.fill = _ALT_FILL

            if header in number_formats and isinstance(value, (int, float)):
                cell.number_format = number_formats[header]
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif header in wrap:
                cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    if records:
        last_column = get_column_letter(len(headers))
        worksheet.auto_filter.ref = f"A1:{last_column}{len(records) + 1}"

    worksheet.page_setup.orientation = "landscape"
    worksheet.page_setup.fitToWidth = 1
    worksheet.page_setup.fitToHeight = 0
    if worksheet.sheet_properties.pageSetUpPr is not None:
        worksheet.sheet_properties.pageSetUpPr.fitToPage = True


def make_xlsx_bytes(dataframe: pd.DataFrame, summary: pd.DataFrame) -> bytes:
    """Створює книгу Excel із аркушами «Дані» та «Зведення»."""

    workbook = Workbook()
    workbook.properties.title = "Статистика Google Business Profile"
    workbook.properties.subject = "Дані Google Business Profile"
    workbook.properties.creator = "Локальна аналітика GBP"

    data_sheet = workbook.active
    data_sheet.title = "Дані"
    _write_sheet(
        data_sheet,
        dataframe,
        EXPORT_COLUMNS,
        widths={
            "Компанія": 30,
            "Рік": 9,
            "Місяць": 14,
            "Нажали подзвонити": 19,
            "Побудували маршрут": 19,
            "Перейшли на сайт": 18,
            "Перегляди фото": 24,
            "Коментар": 42,
        },
        number_formats={
            "Рік": "0",
            "Нажали подзвонити": "#,##0",
            "Побудували маршрут": "#,##0",
            "Перейшли на сайт": "#,##0",
            "Перегляди фото": "#,##0",
        },
        wrap_columns={"Компанія", "Перегляди фото", "Коментар"},
    )

    summary_sheet = workbook.create_sheet("Зведення")
    _write_sheet(
        summary_sheet,
        summary,
        SUMMARY_COLUMNS,
        widths={
            "Компанія": 30,
            "Рік": 9,
            "Нажали подзвонити": 19,
            "Побудували маршрут": 19,
            "Перейшли на сайт": 18,
            "Разом взаємодій": 18,
            "Перегляди фото (число)": 22,
            "Місяців із даними": 18,
            "Текстових приміток до фото": 26,
        },
        number_formats={
            "Рік": "0",
            "Нажали подзвонити": "#,##0",
            "Побудували маршрут": "#,##0",
            "Перейшли на сайт": "#,##0",
            "Разом взаємодій": "#,##0",
            "Перегляди фото (число)": "#,##0",
            "Місяців із даними": "0",
            "Текстових приміток до фото": "0",
        },
        wrap_columns={"Компанія"},
    )

    stream = BytesIO()
    workbook.save(stream)
    return stream.getvalue()


def read_import_file(filename: str, data: bytes) -> pd.DataFrame:
    """Читає CSV або XLSX у DataFrame, не змінюючи типи зайвими перетвореннями."""

    if not data:
        raise ValidationError("Файл порожній.")
    if len(data) > 15 * 1024 * 1024:
        raise ValidationError("Файл завеликий. Максимальний розмір — 15 МБ.")

    suffix = Path(filename).suffix.lower()
    if suffix == ".csv":
        dataframe: pd.DataFrame | None = None
        last_error: Exception | None = None
        for encoding in ("utf-8-sig", "cp1251", "utf-16"):
            try:
                dataframe = pd.read_csv(
                    BytesIO(data),
                    sep=None,
                    engine="python",
                    encoding=encoding,
                    dtype=str,
                    keep_default_na=False,
                )
                break
            except (UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
                last_error = exc
        if dataframe is None:
            raise ValidationError(
                "Не вдалося прочитати CSV. Перевірте кодування (UTF-8) та роздільник."
            ) from last_error
    elif suffix in {".xlsx", ".xlsm"}:
        try:
            dataframe = pd.read_excel(BytesIO(data), engine="openpyxl", dtype=object)
        except Exception as exc:  # openpyxl кидає різні типи помилок для пошкоджених файлів
            raise ValidationError(
                "Не вдалося прочитати Excel-файл. Підтримуються .xlsx та .xlsm."
            ) from exc
    else:
        raise ValidationError("Підтримуються лише файли CSV та Excel (.xlsx).")

    if dataframe.empty:
        raise ValidationError("У файлі немає рядків із даними.")

    dataframe.columns = [" ".join(str(column).split()) for column in dataframe.columns]
    return dataframe


@dataclass(frozen=True)
class ImportPreview:
    """Результат перевірки файлу перед імпортом."""

    rows: tuple[dict[str, Any], ...]
    errors: tuple[str, ...]
    unknown_companies: tuple[str, ...]
    duplicates: tuple[tuple[str, int, int], ...]
    total_rows: int
    invalid_rows: int

    @property
    def valid_rows(self) -> int:
        return len(self.rows)

    @property
    def has_errors(self) -> bool:
        return self.invalid_rows > 0


def parse_import_dataframe(
    dataframe: pd.DataFrame,
    existing_company_names: Iterable[str],
) -> ImportPreview:
    """Перевіряє таблицю і повертає придатні до імпорту рядки та помилки."""

    column_lookup: dict[str, str] = {}
    for column in dataframe.columns:
        key = " ".join(str(column).split()).casefold()
        canonical = _IMPORT_HEADER_MAP.get(key)
        if canonical is None:
            continue
        if canonical in column_lookup:
            raise ValidationError(f"Стовпець «{canonical}» зустрічається у файлі двічі.")
        column_lookup[canonical] = str(column)

    missing_columns = [column for column in EXPORT_COLUMNS if column not in column_lookup]
    if missing_columns:
        raise ValidationError(
            "У файлі бракує стовпців: "
            + ", ".join(f"«{column}»" for column in missing_columns)
            + ". Використайте файл, експортований із цього застосунку."
        )

    selected = dataframe[[column_lookup[column] for column in EXPORT_COLUMNS]].copy()
    selected.columns = list(EXPORT_COLUMNS)
    records = selected.to_dict(orient="records")

    existing_keys = {
        normalize_company_name(name).casefold()
        for name in existing_company_names
        if isinstance(name, str) and name.strip()
    }

    unknown_order: list[str] = []
    unknown_seen: set[str] = set()
    seen_periods: set[tuple[str, int, int]] = set()
    duplicates: list[tuple[str, int, int]] = []
    errors: list[str] = []
    valid_rows: list[dict[str, Any]] = []
    invalid_rows = 0

    for index, record in enumerate(records):
        row_number = index + 2
        try:
            raw_company = record["Компанія"]
            if is_missing(raw_company) or not str(raw_company).strip():
                raise ValidationError("не вказано компанію.")
            company = normalize_company_name(str(raw_company))

            year = parse_year(record["Рік"])
            month = month_number_from_any(record["Місяць"])
            if month is None:
                raise ValidationError(
                    "Місяць: вкажіть назву місяця українською або число від 1 до 12."
                )

            calls = parse_nonnegative_int(record["Нажали подзвонити"], "Нажали подзвонити")
            routes = parse_nonnegative_int(record["Побудували маршрут"], "Побудували маршрут")
            website = parse_nonnegative_int(record["Перейшли на сайт"], "Перейшли на сайт")
            photo = normalize_photo_views(record["Перегляди фото"])
            note = normalize_note(record["Коментар"])
        except ValidationError as exc:
            errors.append(f"Рядок {row_number}: {exc}")
            invalid_rows += 1
            continue

        company_key = company.casefold()
        if company_key not in existing_keys and company_key not in unknown_seen:
            unknown_seen.add(company_key)
            unknown_order.append(company)

        period_key = (company_key, year, month)
        if period_key in seen_periods:
            duplicates.append((company, year, month))
        else:
            seen_periods.add(period_key)

        valid_rows.append(
            {
                "company_name": company,
                "year": year,
                "month": month,
                "calls": calls,
                "routes": routes,
                "website": website,
                "photo_views": photo,
                "note": note,
            }
        )

    return ImportPreview(
        rows=tuple(valid_rows),
        errors=tuple(errors),
        unknown_companies=tuple(unknown_order),
        duplicates=tuple(duplicates),
        total_rows=len(records),
        invalid_rows=invalid_rows,
    )
