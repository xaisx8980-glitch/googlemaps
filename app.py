"""Streamlit-інтерфейс локального застосунку «Статистика GBP».

Запуск: ``streamlit run app.py``
"""

from __future__ import annotations

import html
import hashlib
import inspect
from datetime import date, datetime
from typing import Any, Iterable, Mapping, Sequence

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import database as db
import transfer as tr
from logic import (
    MONTH_NAMES_BY_NUMBER,
    MONTHS_SHORT_UK,
    MONTHS_UK,
    YEAR_MAX,
    YEAR_MIN,
    ComparisonResult,
    Metric,
    ValidationError,
    compare_periods,
    display_photo,
    format_delta,
    format_int,
    format_percent,
    is_missing,
    period_label,
)

APP_TITLE = "Google Business Profile · Статистика"

NAV_LABELS: dict[str, str] = {
    "overview": "📊  Огляд",
    "comparison": "⚖️  Порівняння місяців",
    "entry": "✏️  Внесення даних",
    "companies": "🏢  Компанії",
    "export": "📤  Експорт та імпорт",
}

YEAR_OTHER = "Інший рік…"
MODE_FORM = "Швидка форма (один місяць)"
MODE_TABLE = "Таблиця за рік (усі місяці)"

EDITOR_COLUMNS = [
    "Місяць",
    "Нажали подзвонити",
    "Побудували маршрут",
    "Перейшли на сайт",
    "Перегляди фото",
    "Коментар",
]

CHART_CONFIG = {
    "displaylogo": False,
    "responsive": True,
    "modeBarButtonsToRemove": ["lasso2d", "select2d"],
}

CHART_COLORS = {
    "calls": "#38bdf8",
    "routes": "#a78bfa",
    "website": "#34d399",
    "total": "#38bdf8",
    "photo": "#fbbf24",
    "period_a": "#818cf8",
    "period_b": "#2dd4bf",
}


_CSS = """
<style>
:root {
    --bg: #080d14;
    --panel: #0d1622;
    --panel-2: #101b2a;
    --border: #1d2c3f;
    --border-strong: #2a3d56;
    --text: #e7eef9;
    --muted: #8fa3bf;
    --muted-2: #6f829d;
    --blue: #38bdf8;
    --green: #34d399;
    --red: #f87171;
    --amber: #fbbf24;
    --violet: #a78bfa;
}

html, body, .stApp, button, input, textarea, select {
    font-family: "Source Sans 3", "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
}

html { scroll-behavior: smooth; }

.stApp {
    color: var(--text);
    background:
        radial-gradient(1100px 520px at 80% -8%, rgba(56, 189, 248, 0.12), transparent 62%),
        radial-gradient(850px 430px at 8% 6%, rgba(52, 211, 153, 0.07), transparent 58%),
        linear-gradient(180deg, #080d14 0%, #080d14 55%, #070b11 100%);
    background-attachment: fixed;
}

header[data-testid="stHeader"] {
    background: transparent;
}

[data-testid="stToolbar"] {
    right: 0.6rem;
}

.block-container {
    max-width: 1480px;
    padding-top: 1.9rem;
    padding-bottom: 3.5rem;
}

#MainMenu, footer {
    visibility: hidden;
}

::selection {
    background: rgba(56, 189, 248, 0.28);
    color: #f8fbff;
}

/* ---------- Sidebar ---------- */

[data-testid="stSidebar"] {
    background:
        radial-gradient(340px 240px at 0% 0%, rgba(56, 189, 248, 0.12), transparent 68%),
        linear-gradient(180deg, #0b1420 0%, #080f18 100%);
    border-right: 1px solid rgba(148, 163, 184, 0.12);
}

[data-testid="stSidebar"] > div:first-child {
    padding-top: 1rem;
}

[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
    padding-top: 0.4rem;
}

.brand {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 6px 2px 18px;
}

.brand-icon {
    width: 44px;
    height: 44px;
    display: grid;
    place-items: center;
    border-radius: 14px;
    background: linear-gradient(145deg, rgba(56, 189, 248, 0.25), rgba(45, 212, 191, 0.12));
    border: 1px solid rgba(56, 189, 248, 0.38);
    box-shadow: 0 12px 26px rgba(2, 132, 199, 0.18);
    font-size: 1.25rem;
}

.brand-title {
    font-size: 1rem;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #f4f9ff;
    line-height: 1.2;
}

.brand-sub {
    font-size: 0.72rem;
    color: var(--muted-2);
    margin-top: 2px;
    letter-spacing: 0.02em;
}

.side-label {
    margin: 14px 0 6px;
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--muted-2);
}

.side-rule {
    height: 1px;
    margin: 12px 0 2px;
    background: linear-gradient(90deg, rgba(148, 163, 184, 0.2), transparent);
}

[data-testid="stSidebar"] [role="radiogroup"] {
    width: 100%;
    align-items: stretch;
    gap: 0.22rem;
}

[data-testid="stSidebar"] [data-testid="stElementContainer"]:has([role="radiogroup"]) {
    width: 100%;
}

[data-testid="stSidebar"] [role="radiogroup"] > div {
    width: 100%;
}

[data-testid="stSidebar"] [data-testid="stRadioOption"],
[data-testid="stSidebar"] label[data-baseweb="radio"] {
    display: flex;
    align-items: center;
    width: 100%;
    box-sizing: border-box;
    padding: 0.52rem 0.62rem;
    margin: 0;
    border-radius: 0.72rem;
    border: 1px solid transparent;
    transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child,
[data-testid="stSidebar"] label[data-baseweb="radio"] > div:first-child {
    display: none;
}

[data-testid="stSidebar"] [data-testid="stRadioOption"] > div {
    width: 100%;
}

[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover,
[data-testid="stSidebar"] label[data-baseweb="radio"]:hover {
    background: rgba(56, 189, 248, 0.07);
    border-color: rgba(56, 189, 248, 0.12);
}

[data-testid="stSidebar"] [data-testid="stRadioOption"]:has(input:checked),
[data-testid="stSidebar"] label[data-baseweb="radio"]:has(input:checked) {
    background: linear-gradient(90deg, rgba(56, 189, 248, 0.17), rgba(56, 189, 248, 0.035));
    border-color: rgba(56, 189, 248, 0.24);
    box-shadow: inset 2px 0 0 var(--blue);
}

[data-testid="stSidebar"] [data-testid="stRadioOption"] p,
[data-testid="stSidebar"] label[data-baseweb="radio"] p {
    font-size: 0.9rem;
    line-height: 1.25;
    color: #cad8ea;
}

[data-testid="stSidebar"] [data-testid="stRadioOption"]:has(input:checked) p,
[data-testid="stSidebar"] label[data-baseweb="radio"]:has(input:checked) p {
    color: #f3f9ff;
    font-weight: 600;
}

[data-testid="stSidebar"] [data-testid="stSelectbox"] label {
    color: var(--muted);
    font-size: 0.78rem;
}

.side-footer {
    margin-top: 24px;
    padding: 14px 15px;
    border: 1px solid rgba(148, 163, 184, 0.12);
    border-radius: 14px;
    background: rgba(8, 15, 24, 0.45);
    color: var(--muted-2);
    font-size: 0.74rem;
    line-height: 1.45;
}

.side-footer-title {
    display: flex;
    align-items: center;
    gap: 7px;
    margin-bottom: 5px;
    color: #cfe1f4;
    font-size: 0.77rem;
    font-weight: 700;
}

.meta-dot {
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 999px;
    background: var(--green);
    box-shadow: 0 0 0 4px rgba(52, 211, 153, 0.12);
}

.side-meta {
    margin-top: 8px;
    color: var(--muted-2);
    font-size: 0.73rem;
}

/* ---------- Hero ---------- */

.hero {
    position: relative;
    overflow: hidden;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 24px;
    margin: 2px 0 20px;
    padding: 30px 32px 28px;
    border: 1px solid rgba(56, 189, 248, 0.16);
    border-radius: 24px;
    background:
        linear-gradient(125deg, rgba(17, 29, 45, 0.96) 0%, rgba(10, 18, 29, 0.94) 62%, rgba(11, 23, 36, 0.96) 100%);
    box-shadow: 0 26px 70px rgba(0, 0, 0, 0.28);
}

.hero::before {
    content: "";
    position: absolute;
    top: -130px;
    right: -70px;
    width: 360px;
    height: 360px;
    border-radius: 999px;
    background: radial-gradient(circle, rgba(56, 189, 248, 0.22), rgba(56, 189, 248, 0.02) 58%, transparent 70%);
    pointer-events: none;
}

.hero::after {
    content: "";
    position: absolute;
    left: 0;
    right: 0;
    top: 0;
    height: 1px;
    background: linear-gradient(90deg, transparent, rgba(125, 211, 252, 0.55), transparent);
    pointer-events: none;
}

.hero-copy {
    position: relative;
    z-index: 1;
    max-width: 900px;
}

.hero-kicker {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 10px;
    color: #7dd3fc;
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: 0.16em;
    text-transform: uppercase;
}

.hero-kicker::before {
    content: "";
    width: 20px;
    height: 1px;
    background: #38bdf8;
}

.hero .hero-copy h1.hero-title {
    margin: 0;
    padding: 0;
    color: #f5f9ff;
    font-size: clamp(1.75rem, 3.1vw, 2.65rem);
    font-weight: 800;
    line-height: 1.08;
    letter-spacing: -0.045em;
}

.hero .hero-copy p.hero-sub {
    max-width: 790px;
    margin: 11px 0 0;
    padding: 0;
    color: #a9bbd2;
    font-size: 0.96rem;
    line-height: 1.5;
}

.hero-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 18px;
}

.hero-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 5px 11px;
    border-radius: 999px;
    border: 1px solid rgba(148, 163, 184, 0.2);
    background: rgba(7, 14, 24, 0.42);
    color: #c8d8eb;
    font-size: 0.76rem;
    font-weight: 600;
}

.hero-chip:first-child {
    border-color: rgba(56, 189, 248, 0.28);
    color: #dff4ff;
}

/* ---------- Typography / sections ---------- */

.section-head {
    margin: 26px 0 11px;
}

.section-head h2 {
    margin: 0;
    padding: 0;
    color: #f3f8ff;
    font-size: 1.18rem;
    font-weight: 750;
    letter-spacing: -0.02em;
}

.section-head .section-sub {
    margin: 5px 0 0;
    color: var(--muted);
    font-size: 0.82rem;
    line-height: 1.45;
}

.data-caption {
    margin: -2px 0 14px;
    color: var(--muted);
    font-size: 0.8rem;
    line-height: 1.5;
}

.data-caption strong {
    color: #cfe0f4;
    font-weight: 650;
}

.muted {
    color: var(--muted-2);
}

.small-caption {
    margin-top: 7px;
    color: var(--muted-2);
    font-size: 0.76rem;
    line-height: 1.45;
}

/* ---------- KPI cards ---------- */

.kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 12px;
    margin-bottom: 4px;
}

.kpi-card {
    position: relative;
    overflow: hidden;
    min-height: 132px;
    padding: 17px 18px 15px;
    border: 1px solid var(--border);
    border-radius: 18px;
    background: linear-gradient(155deg, rgba(17, 28, 44, 0.93), rgba(11, 19, 31, 0.96));
    box-shadow: 0 14px 34px rgba(0, 0, 0, 0.16);
}

.kpi-card::before {
    content: "";
    position: absolute;
    top: 0;
    left: 18px;
    right: 18px;
    height: 2px;
    border-radius: 999px;
    background: linear-gradient(90deg, var(--accent, #38bdf8), transparent);
    opacity: 0.85;
}

.kpi-card::after {
    content: "";
    position: absolute;
    top: -36px;
    right: -30px;
    width: 110px;
    height: 110px;
    border-radius: 999px;
    background: radial-gradient(circle, var(--accent-glow, rgba(56, 189, 248, 0.18)), transparent 68%);
    pointer-events: none;
}

.kpi-card.tone-blue { --accent: #38bdf8; --accent-glow: rgba(56, 189, 248, 0.2); }
.kpi-card.tone-violet { --accent: #a78bfa; --accent-glow: rgba(167, 139, 250, 0.18); }
.kpi-card.tone-green { --accent: #34d399; --accent-glow: rgba(52, 211, 153, 0.18); }
.kpi-card.tone-amber { --accent: #fbbf24; --accent-glow: rgba(251, 191, 36, 0.16); }
.kpi-card.tone-cyan { --accent: #22d3ee; --accent-glow: rgba(34, 211, 238, 0.18); }

.kpi-label {
    position: relative;
    z-index: 1;
    color: #8fa5c1;
    font-size: 0.75rem;
    font-weight: 650;
    letter-spacing: 0.015em;
}

.kpi-value {
    position: relative;
    z-index: 1;
    margin-top: 9px;
    color: #f6faff;
    font-size: clamp(1.45rem, 2.15vw, 2rem);
    font-weight: 820;
    line-height: 1.08;
    letter-spacing: -0.04em;
    font-variant-numeric: tabular-nums;
}

.kpi-hint {
    position: relative;
    z-index: 1;
    margin-top: 9px;
    color: #7f93ae;
    font-size: 0.7rem;
    line-height: 1.35;
}

/* ---------- Tables ---------- */

.table-wrap {
    overflow-x: auto;
    margin-top: 8px;
    border: 1px solid var(--border);
    border-radius: 16px;
    background: rgba(11, 19, 30, 0.68);
    box-shadow: 0 16px 36px rgba(0, 0, 0, 0.14);
}

.summary-table, .compare-table {
    width: 100%;
    margin: 0;
    border-collapse: collapse;
    color: #d8e4f3;
    font-size: 0.84rem;
    font-variant-numeric: tabular-nums;
}

.summary-table th, .compare-table th {
    padding: 13px 15px;
    border-bottom: 1px solid #223247;
    background: rgba(16, 28, 44, 0.92);
    color: #8fa6c3;
    font-size: 0.69rem;
    font-weight: 750;
    letter-spacing: 0.075em;
    text-align: left;
    text-transform: uppercase;
    white-space: nowrap;
}

.summary-table td, .compare-table td {
    padding: 13px 15px;
    border-bottom: 1px solid rgba(31, 48, 69, 0.65);
    vertical-align: middle;
}

.summary-table tbody tr:nth-child(even) {
    background: rgba(255, 255, 255, 0.012);
}

.summary-table tbody tr:last-child td, .compare-table tbody tr:last-child td {
    border-bottom: 0;
}

.summary-table th.num, .summary-table td.num,
.compare-table th.num, .compare-table td.num {
    text-align: right;
}

.summary-table tfoot td {
    padding: 13px 15px;
    border-top: 1px solid #263a52;
    background: rgba(17, 31, 49, 0.92);
    color: #f0f7ff;
    font-weight: 750;
}

.summary-table .company-name {
    color: #eff6ff;
    font-weight: 650;
}

.leader-badge {
    display: inline-block;
    margin-left: 8px;
    padding: 2px 7px;
    border: 1px solid rgba(52, 211, 153, 0.35);
    border-radius: 999px;
    background: rgba(52, 211, 153, 0.11);
    color: #86efac;
    font-size: 0.62rem;
    font-weight: 750;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    white-space: nowrap;
}

.share-cell {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 9px;
    min-width: 140px;
}

.share-track {
    width: 66px;
    height: 6px;
    overflow: hidden;
    border-radius: 999px;
    background: #1d2d41;
}

.share-fill {
    display: block;
    height: 100%;
    border-radius: inherit;
    background: linear-gradient(90deg, #38bdf8, #2dd4bf);
}

.share-value {
    min-width: 45px;
    color: #c8daee;
    text-align: right;
}

/* ---------- Comparison ---------- */

.period-head {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 2px 0 13px;
}

.period-tag {
    display: inline-flex;
    align-items: center;
    padding: 5px 10px;
    border-radius: 999px;
    font-size: 0.7rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
}

.period-a .period-tag {
    border: 1px solid rgba(129, 140, 248, 0.35);
    background: rgba(129, 140, 248, 0.13);
    color: #c7d2fe;
}

.period-b .period-tag {
    border: 1px solid rgba(45, 212, 191, 0.35);
    background: rgba(45, 212, 191, 0.12);
    color: #99f6e4;
}

.period-role {
    color: var(--muted-2);
    font-size: 0.76rem;
}

.compare-banner {
    display: flex;
    align-items: center;
    gap: 18px;
    margin: 3px 0 12px;
    padding: 21px 24px;
    border: 1px solid var(--border-strong);
    border-radius: 20px;
    background: linear-gradient(125deg, rgba(17, 28, 44, 0.95), rgba(11, 19, 31, 0.92));
    box-shadow: 0 18px 44px rgba(0, 0, 0, 0.18);
}

.compare-banner.up {
    border-color: rgba(52, 211, 153, 0.32);
    background: linear-gradient(125deg, rgba(9, 52, 41, 0.72), rgba(10, 24, 32, 0.94) 68%);
}

.compare-banner.down {
    border-color: rgba(248, 113, 113, 0.32);
    background: linear-gradient(125deg, rgba(64, 20, 28, 0.74), rgba(20, 18, 27, 0.94) 68%);
}

.compare-banner.flat {
    border-color: rgba(148, 163, 184, 0.28);
}

.compare-banner.na {
    border-color: rgba(251, 191, 36, 0.28);
    background: linear-gradient(125deg, rgba(57, 40, 12, 0.56), rgba(18, 22, 29, 0.94) 68%);
}

.banner-icon {
    flex: 0 0 auto;
    display: grid;
    place-items: center;
    width: 52px;
    height: 52px;
    border-radius: 16px;
    background: rgba(255, 255, 255, 0.045);
    color: #cbd5e1;
    font-size: 1.45rem;
    font-weight: 800;
}

.compare-banner.up .banner-icon { color: #86efac; }
.compare-banner.down .banner-icon { color: #fca5a5; }
.compare-banner.na .banner-icon { color: #fcd34d; }

.banner-copy {
    min-width: 0;
    flex: 1 1 auto;
}

.banner-kicker {
    color: var(--muted-2);
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
}

.banner-title {
    margin-top: 4px;
    color: #f5faff;
    font-size: 1.1rem;
    font-weight: 750;
    letter-spacing: -0.015em;
}

.banner-text {
    margin-top: 4px;
    color: #afc1d6;
    font-size: 0.83rem;
    line-height: 1.45;
}

.banner-metrics {
    display: flex;
    align-items: stretch;
    gap: 24px;
    flex: 0 0 auto;
    padding-left: 20px;
    border-left: 1px solid rgba(148, 163, 184, 0.16);
}

.banner-metric-block {
    min-width: 78px;
    text-align: right;
}

.banner-metric-label {
    color: var(--muted-2);
    font-size: 0.65rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
}

.banner-change, .banner-percent {
    margin-top: 5px;
    color: #edf6ff;
    font-size: 1.65rem;
    font-weight: 800;
    line-height: 1;
    letter-spacing: -0.04em;
    font-variant-numeric: tabular-nums;
}

.compare-banner.up .banner-change,
.compare-banner.up .banner-percent { color: #6ee7b7; }
.compare-banner.down .banner-change,
.compare-banner.down .banner-percent { color: #fca5a5; }

td.pos, .pos, td.up, .up { color: #4ade80; font-weight: 700; }
td.neg, .neg, td.down, .down { color: #f87171; font-weight: 700; }
td.flat, .flat { color: #cbd5e1; }
td.na, .na { color: #667b96; }

.compare-table th .th-sub {
    display: block;
    margin-top: 4px;
    color: #6f86a3;
    font-size: 0.64rem;
    font-weight: 600;
    letter-spacing: 0.01em;
    text-transform: none;
}

.compare-table td:first-child {
    color: #dbe8f7;
    font-weight: 600;
}

.compare-table tr.total-row td {
    border-top: 1px solid #263a52;
    background: rgba(17, 31, 49, 0.72);
    color: #f1f8ff;
    font-weight: 750;
}

.compare-table .photo-text {
    color: #d7c7aa;
    font-weight: 500;
}

.table-footnote {
    margin-top: 9px;
    color: var(--muted-2);
    font-size: 0.73rem;
    line-height: 1.5;
}

/* ---------- Notes / utility cards ---------- */

.note-card {
    min-height: 82px;
    padding: 14px 16px;
    border: 1px solid var(--border);
    border-radius: 14px;
    background: rgba(12, 21, 34, 0.66);
}

.note-label {
    margin-bottom: 6px;
    color: var(--muted-2);
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.07em;
    text-transform: uppercase;
}

.note-text {
    color: #c9d9eb;
    font-size: 0.84rem;
    line-height: 1.45;
    white-space: pre-wrap;
}

.month-status {
    margin: -4px 0 10px;
    padding: 11px 14px;
    border: 1px solid var(--border);
    border-radius: 12px;
    background: rgba(12, 21, 34, 0.55);
    color: #aebfd4;
    font-size: 0.8rem;
}

.month-status strong {
    color: #e6f2ff;
}

.form-note {
    margin-top: 10px;
    color: var(--muted-2);
    font-size: 0.75rem;
    line-height: 1.5;
}

.company-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 9px;
    margin: 1px 0 12px;
}

.company-head .company-title {
    color: #f3f9ff;
    font-size: 1.1rem;
    font-weight: 750;
    letter-spacing: -0.015em;
}

.company-chip {
    display: inline-flex;
    padding: 3px 9px;
    border: 1px solid rgba(148, 163, 184, 0.17);
    border-radius: 999px;
    background: rgba(7, 14, 24, 0.35);
    color: #94a9c4;
    font-size: 0.68rem;
    font-weight: 600;
}

.danger-caption {
    color: #b77b7b;
    font-size: 0.75rem;
    line-height: 1.45;
}

.import-stats {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin: 9px 0 11px;
}

.import-stat {
    display: inline-flex;
    align-items: center;
    padding: 4px 10px;
    border: 1px solid var(--border);
    border-radius: 999px;
    background: rgba(7, 14, 24, 0.38);
    color: #a9bbd2;
    font-size: 0.72rem;
    font-weight: 600;
}

.import-stat.good {
    border-color: rgba(52, 211, 153, 0.25);
    color: #86efac;
}

.import-stat.bad {
    border-color: rgba(248, 113, 113, 0.25);
    color: #fca5a5;
}

/* ---------- Streamlit widgets ---------- */

div[data-testid="stForm"] {
    padding: 1rem 1.1rem 0.9rem;
    border: 1px solid var(--border);
    border-radius: 16px;
    background: rgba(11, 19, 31, 0.52);
}

div[data-testid="stVerticalBlockBorderWrapper"] {
    border-color: var(--border) !important;
    border-radius: 18px !important;
    background: rgba(11, 19, 31, 0.46);
}

div[data-testid="stExpander"] details {
    border: 1px solid var(--border);
    border-radius: 13px;
    background: rgba(11, 19, 31, 0.42);
}

[data-testid="stPlotlyChart"] {
    overflow: hidden;
    padding: 4px 8px 0;
    border: 1px solid rgba(29, 44, 63, 0.85);
    border-radius: 18px;
    background: linear-gradient(155deg, rgba(14, 24, 38, 0.78), rgba(10, 17, 28, 0.55));
}

[data-testid="stDataFrame"], [data-testid="stDataEditor"] {
    overflow: hidden;
    border: 1px solid var(--border);
    border-radius: 14px;
}

.stTabs [role="tablist"] {
    display: inline-flex;
    gap: 0.28rem;
    width: fit-content;
    margin-bottom: 7px;
    padding: 0.28rem;
    border: 1px solid var(--border);
    border-radius: 12px;
    background: rgba(11, 19, 31, 0.62);
}

.stTabs [data-testid="stTab"] {
    height: 2.15rem;
    padding: 0 0.85rem;
    border-radius: 9px;
    color: #91a5bf;
    font-size: 0.82rem;
    font-weight: 600;
}

.stTabs [data-testid="stTab"][aria-selected="true"] {
    background: rgba(56, 189, 248, 0.13);
    color: #e7f7ff !important;
}

.stTabs .react-aria-SelectionIndicator {
    display: none;
}

.stTabs [role="tabpanel"] {
    padding-top: 10px;
}

.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
    min-height: 2.42rem;
    border: 1px solid #2b3e58;
    border-radius: 10px;
    background: rgba(17, 29, 45, 0.8);
    color: #e5eef9;
    font-weight: 650;
    transition: background 0.15s ease, border-color 0.15s ease, color 0.15s ease, transform 0.1s ease;
}

.stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {
    border-color: rgba(56, 189, 248, 0.55);
    background: rgba(29, 51, 74, 0.88);
    color: #f0f9ff;
}

.stButton > button:active, .stDownloadButton > button:active, .stFormSubmitButton > button:active {
    transform: translateY(1px);
}

.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"],
.stFormSubmitButton > button[kind="primary"],
button[kind="primaryFormSubmit"] {
    border-color: transparent;
    background: linear-gradient(135deg, #0ea5e9 0%, #2563eb 100%);
    color: #ffffff;
    box-shadow: 0 10px 22px rgba(14, 165, 233, 0.2);
}

.stButton > button[kind="primary"]:hover, .stDownloadButton > button[kind="primary"]:hover,
.stFormSubmitButton > button[kind="primary"]:hover,
button[kind="primaryFormSubmit"]:hover {
    background: linear-gradient(135deg, #38bdf8 0%, #3b82f6 100%);
    color: #ffffff;
}

.stButton > button:disabled, .stDownloadButton > button:disabled,
.stFormSubmitButton > button:disabled {
    opacity: 0.42;
    cursor: not-allowed;
}

div[data-testid="stAlert"] {
    border-radius: 12px;
}

div[data-testid="stSelectbox"] label, div[data-testid="stNumberInput"] label,
div[data-testid="stTextInput"] label, div[data-testid="stTextArea"] label,
div[data-testid="stFileUploader"] label {
    color: #9fb2ca;
    font-size: 0.78rem;
    font-weight: 600;
}

div[data-baseweb="input"] > div, div[data-baseweb="select"] > div,
div[data-baseweb="textarea"] > div {
    border-color: #25374d !important;
    border-radius: 10px !important;
    background-color: rgba(9, 16, 27, 0.72) !important;
}

div[data-baseweb="input"] > div:focus-within, div[data-baseweb="select"] > div:focus-within,
div[data-baseweb="textarea"] > div:focus-within {
    border-color: rgba(56, 189, 248, 0.62) !important;
    box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.16);
}

[data-testid="stSidebar"] div[data-baseweb="select"] > div {
    background-color: rgba(12, 22, 35, 0.9) !important;
}

[data-testid="stFileUploader"] section {
    border: 1px dashed rgba(56, 189, 248, 0.3);
    border-radius: 14px;
    background: rgba(10, 18, 29, 0.55);
}

[data-testid="stFileUploaderDropzoneInstructions"] {
    display: none;
}

[data-testid="stFileUploaderDropzone"] button p {
    display: none;
}

[data-testid="stFileUploaderDropzone"] button::after {
    content: "Обрати файл";
    color: #e5eef9;
    font-size: 0.875rem;
    font-weight: 650;
}

[data-testid="stFileUploaderDropzone"] button:not(:has([data-testid="stIconMaterial"])) {
    font-size: 0;
}

/* ---------- Footer ---------- */

.app-footer {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 10px;
    margin-top: 34px;
    padding-top: 16px;
    border-top: 1px solid rgba(148, 163, 184, 0.12);
    color: #62758e;
    font-size: 0.74rem;
}

@media (max-width: 900px) {
    .block-container {
        padding-left: 1rem;
        padding-right: 1rem;
        padding-top: 1rem;
    }
    .hero {
        padding: 22px 20px;
        border-radius: 20px;
    }
    .hero-sub {
        font-size: 0.9rem;
    }
    .compare-banner {
        flex-wrap: wrap;
        align-items: flex-start;
        padding: 18px;
    }
    .banner-metrics {
        width: 100%;
        padding-top: 12px;
        padding-left: 0;
        border-top: 1px solid rgba(148, 163, 184, 0.14);
        border-left: 0;
        justify-content: flex-start;
    }
    .banner-metric-block {
        text-align: left;
    }
}
</style>
"""


# ---------------------------------------------------------------------------
# Загальні допоміжні функції
# ---------------------------------------------------------------------------


def esc(value: Any) -> str:
    """HTML-екранування для безпечного виводу користувацьких даних."""

    return html.escape(str(value), quote=True)


def plural_uk(number: int, one: str, few: str, many: str) -> str:
    """Українська форма множини для числівників."""

    number = abs(int(number))
    if number % 10 == 1 and number % 100 != 11:
        return one
    if number % 10 in (2, 3, 4) and number % 100 not in (12, 13, 14):
        return few
    return many


def stretch_kwargs(func: Any) -> dict[str, Any]:
    """Повна ширина компонента для різних версій Streamlit."""

    try:
        width = inspect.signature(func).parameters.get("width")
    except (TypeError, ValueError):
        width = None
    if width is not None and width.default in ("stretch", "content"):
        return {"width": "stretch"}
    return {"use_container_width": True}


def set_flash(kind: str, message: str) -> None:
    st.session_state["_flash"] = (kind, message)


def show_flash() -> None:
    flash = st.session_state.pop("_flash", None)
    if not flash:
        return
    kind, message = flash
    renderer = {
        "success": st.success,
        "error": st.error,
        "info": st.info,
        "warning": st.warning,
    }.get(kind, st.info)
    renderer(message)


def safe_selectbox(
    label: str,
    options: Sequence[Any],
    key: str,
    index: int = 0,
    format_func: Any = str,
    **kwargs: Any,
) -> Any:
    """Selectbox, який не падає, якщо збережений вибір зник із переліку."""

    option_list = list(options)
    if not option_list:
        return None
    index = max(0, min(index, len(option_list) - 1))
    if key in st.session_state and st.session_state[key] not in option_list:
        st.session_state.pop(key, None)
    return st.selectbox(
        label,
        option_list,
        index=index,
        key=key,
        format_func=format_func,
        **kwargs,
    )


def format_timestamp(value: str | None) -> str:
    if not value:
        return "—"
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return str(value)
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone()
    return parsed.strftime("%d.%m.%Y %H:%M")


def format_share(value: float) -> str:
    if abs(value - round(value)) < 0.05:
        return f"{int(round(value))}%"
    return f"{value:.1f}".replace(".", ",") + "%"


def month_label(month: int) -> str:
    return MONTH_NAMES_BY_NUMBER[int(month)]


def entry_year_pending(company_id: int, year: int) -> None:
    st.session_state["_entry_year_pending"] = {
        "company_id": int(company_id),
        "year": int(year),
    }


def data_year_choices(company_id: int) -> list[int]:
    """Роки для випадаючого списку: наявні дані + найближчі роки."""

    today_year = date.today().year
    years = {int(year) for year in db.list_years(company_id)}
    years.update(range(today_year - 2, today_year + 3))
    years.add(2026)
    return sorted(years)


def comparison_year_choices(company_id: int) -> list[int]:
    return data_year_choices(company_id)


def render_hero(
    kicker: str,
    title: str,
    subtitle: str,
    chips: Sequence[str] = (),
) -> None:
    chips_html = "".join(f'<span class="hero-chip">{esc(chip)}</span>' for chip in chips)
    st.markdown(
        f"""
<section class="hero">
  <div class="hero-copy">
    <div class="hero-kicker">{esc(kicker)}</div>
    <h1 class="hero-title">{esc(title)}</h1>
    <p class="hero-sub">{esc(subtitle)}</p>
    <div class="hero-chips">{chips_html}</div>
  </div>
</section>
""",
        unsafe_allow_html=True,
    )


def render_section(title: str, subtitle: str | None = None) -> None:
    subtitle_html = f'<p class="section-sub">{esc(subtitle)}</p>' if subtitle else ""
    st.markdown(
        f'<div class="section-head"><h2>{esc(title)}</h2>{subtitle_html}</div>',
        unsafe_allow_html=True,
    )


def render_kpi_cards(cards: Sequence[Mapping[str, str]]) -> None:
    card_html = "".join(
        f"""
<div class="kpi-card tone-{esc(card.get("tone", "blue"))}">
  <div class="kpi-label">{esc(card["label"])}</div>
  <div class="kpi-value">{esc(card["value"])}</div>
  <div class="kpi-hint">{esc(card.get("hint", ""))}</div>
</div>
"""
        for card in cards
    )
    st.markdown(f'<div class="kpi-grid">{card_html}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Підготовка даних для сторінок
# ---------------------------------------------------------------------------


def summarize_metrics(metrics: Iterable[Metric]) -> dict[str, Any]:
    """Суми й кількість заповнених місяців для набору Metric."""

    metric_list = list(metrics)
    calls = [metric.calls for metric in metric_list if metric.calls is not None]
    routes = [metric.routes for metric in metric_list if metric.routes is not None]
    website = [metric.website for metric in metric_list if metric.website is not None]
    totals = [
        metric.total_interactions
        for metric in metric_list
        if metric.total_interactions is not None
    ]
    photos = [metric.photo_number for metric in metric_list if metric.photo_number is not None]

    return {
        "calls": sum(calls) if calls else None,
        "routes": sum(routes) if routes else None,
        "website": sum(website) if website else None,
        "total": sum(totals) if totals else None,
        "photo_sum": sum(photos) if photos else None,
        "photo_note_count": sum(
            1 for metric in metric_list if isinstance(metric.photo_views, str)
        ),
        "active_months": sum(1 for metric in metric_list if metric.has_any_data),
        "has_data": any(metric.has_any_data for metric in metric_list),
    }


def monthly_series(records: Mapping[int, Mapping[str, Any]]) -> pd.DataFrame:
    """12 місяців у вигляді DataFrame для графіків."""

    rows: list[dict[str, Any]] = []
    for month in range(1, 13):
        metric = db.metric_object(records.get(month))
        rows.append(
            {
                "month": month,
                "label": MONTHS_UK[month - 1],
                "short_label": MONTHS_SHORT_UK[month - 1],
                "calls": metric.calls,
                "routes": metric.routes,
                "website": metric.website,
                "total": metric.total_interactions,
                "photo": metric.photo_number,
            }
        )
    frame = pd.DataFrame(rows)
    for column in ("calls", "routes", "website", "total", "photo"):
        frame[column] = frame[column].astype("Int64")
    return frame


def text_photo_notes(records: Mapping[int, Mapping[str, Any]]) -> list[tuple[int, str]]:
    notes: list[tuple[int, str]] = []
    for month in range(1, 13):
        metric = db.metric_object(records.get(month))
        if isinstance(metric.photo_views, str):
            notes.append((month, metric.photo_views))
    return notes


def last_update(records: Mapping[int, Mapping[str, Any]]) -> str | None:
    timestamps = [
        str(row["updated_at"])
        for row in records.values()
        if row and row.get("updated_at")
    ]
    return max(timestamps) if timestamps else None


def build_overview_year_dataframe(
    records: Mapping[int, Mapping[str, Any]],
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for month in range(1, 13):
        metric = db.metric_object(records.get(month))
        rows.append(
            {
                "Місяць": MONTHS_UK[month - 1],
                "Дзвінки": metric.calls,
                "Маршрути": metric.routes,
                "Перейшли на сайт": metric.website,
                "Фото": display_photo(metric.photo_views),
                "Коментар": metric.note or "",
                "Взаємодії": metric.total_interactions,
            }
        )
    frame = pd.DataFrame(rows)
    for column in ("Дзвінки", "Маршрути", "Перейшли на сайт", "Взаємодії"):
        frame[column] = frame[column].astype("Int64")
    return frame


def build_year_editor_dataframe(
    records: Mapping[int, Mapping[str, Any]],
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for month in range(1, 13):
        metric = db.metric_object(records.get(month))
        rows.append(
            {
                "Місяць": MONTHS_UK[month - 1],
                "Нажали подзвонити": metric.calls,
                "Побудували маршрут": metric.routes,
                "Перейшли на сайт": metric.website,
                "Перегляди фото": "" if metric.photo_views is None else str(metric.photo_views),
                "Коментар": metric.note or "",
            }
        )
    frame = pd.DataFrame(rows, columns=EDITOR_COLUMNS)
    for column in (
        "Нажали подзвонити",
        "Побудували маршрут",
        "Перейшли на сайт",
    ):
        frame[column] = frame[column].astype("Int64")
    return frame


def export_preview_dataframe(frame: pd.DataFrame) -> pd.DataFrame:
    """Копія таблиці експорту для показу в Streamlit.

    У стовпці «Перегляди фото» можуть змішуватися числа й текст. Для
    прев'ю показуємо всі значення як текст, щоб уникнути попереджень
    Arrow і зберегти однакове відображення чисел та приміток.
    """

    preview = frame.copy()
    if "Перегляди фото" in preview.columns:
        preview["Перегляди фото"] = [
            ""
            if is_missing(value)
            else (str(value) if isinstance(value, str) else format_int(int(value)))
            for value in preview["Перегляди фото"].tolist()
        ]
    return preview


def build_company_summary(
    companies: Sequence[Mapping[str, Any]],
    year: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Зведення по всіх компаніях за рік."""

    rows: list[dict[str, Any]] = []
    footer: dict[str, Any] = {
        "calls": 0,
        "routes": 0,
        "website": 0,
        "total": 0,
        "photo_sum": 0,
        "has_data": False,
    }

    for company in companies:
        records = db.fetch_year_metrics(int(company["id"]), year)
        metrics = [db.metric_object(records.get(month)) for month in range(1, 13)]
        stats = summarize_metrics(metrics)
        rows.append(
            {
                "id": int(company["id"]),
                "name": company["name"],
                **stats,
            }
        )
        for key in ("calls", "routes", "website", "total", "photo_sum"):
            footer[key] += int(stats[key] or 0)
        footer["has_data"] = footer["has_data"] or bool(stats["has_data"])

    max_total = max(
        (row["total"] for row in rows if row["total"] is not None),
        default=0,
    )
    total_all = int(footer["total"] or 0)

    for row in rows:
        total = row["total"]
        row["share"] = (total / total_all * 100) if total is not None and total_all > 0 else 0.0
        row["leader"] = total is not None and total > 0 and total == max_total

    rows.sort(
        key=lambda row: (
            -(row["total"] if row["total"] is not None else -1),
            str(row["name"]).casefold(),
        )
    )
    return rows, footer


def render_company_summary(
    rows: Sequence[Mapping[str, Any]],
    footer: Mapping[str, Any],
    year: int,
) -> None:
    if not rows or not footer.get("has_data"):
        st.info(
            f"За {year} рік ще немає даних у жодній компанії. "
            "Додайте показники на сторінці «Внесення даних»."
        )
        return

    total_all = int(footer.get("total") or 0)
    body_rows: list[str] = []

    for row in rows:
        leader = (
            '<span class="leader-badge">лідер</span>' if row.get("leader") else ""
        )
        calls = (
            '<span class="na">—</span>'
            if row["calls"] is None
            else esc(format_int(row["calls"]))
        )
        routes = (
            '<span class="na">—</span>'
            if row["routes"] is None
            else esc(format_int(row["routes"]))
        )
        website = (
            '<span class="na">—</span>'
            if row["website"] is None
            else esc(format_int(row["website"]))
        )
        photo = (
            '<span class="na">—</span>'
            if row["photo_sum"] is None
            else esc(format_int(row["photo_sum"]))
        )
        total = (
            '<span class="na">—</span>'
            if row["total"] is None
            else esc(format_int(row["total"]))
        )
        share = float(row.get("share", 0.0))
        if total_all > 0:
            share_html = (
                '<div class="share-cell">'
                f'<div class="share-track"><span class="share-fill" style="width:{min(max(share, 0.0), 100.0):.1f}%"></span></div>'
                f'<span class="share-value">{esc(format_share(share))}</span>'
                "</div>"
            )
        else:
            share_html = '<span class="na">—</span>'

        body_rows.append(
            "<tr>"
            f'<td><span class="company-name">{esc(row["name"])}</span>{leader}</td>'
            f'<td class="num">{calls}</td>'
            f'<td class="num">{routes}</td>'
            f'<td class="num">{website}</td>'
            f'<td class="num">{photo}</td>'
            f'<td class="num">{total}</td>'
            f'<td class="num">{share_html}</td>'
            "</tr>"
        )

    footer_share = (
        '<div class="share-cell">'
        '<div class="share-track"><span class="share-fill" style="width:100%"></span></div>'
        '<span class="share-value">100%</span>'
        "</div>"
        if total_all > 0
        else '<span class="na">—</span>'
    )
    footer_row = (
        "<tfoot><tr>"
        f'<td>Усього за {year} рік</td>'
        f'<td class="num">{esc(format_int(int(footer["calls"] or 0)))}</td>'
        f'<td class="num">{esc(format_int(int(footer["routes"] or 0)))}</td>'
        f'<td class="num">{esc(format_int(int(footer["website"] or 0)))}</td>'
        f'<td class="num">{esc(format_int(int(footer["photo_sum"] or 0)))}</td>'
        f'<td class="num">{esc(format_int(total_all))}</td>'
        f'<td class="num">{footer_share}</td>'
        "</tr></tfoot>"
    )

    st.markdown(
        f"""
<div class="table-wrap">
<table class="summary-table">
  <thead>
    <tr>
      <th>Компанія</th>
      <th class="num">Дзвінки</th>
      <th class="num">Маршрути</th>
      <th class="num">Перейшли на сайт</th>
      <th class="num">Фото</th>
      <th class="num">Разом взаємодій</th>
      <th class="num">Частка</th>
    </tr>
  </thead>
  <tbody>{''.join(body_rows)}</tbody>
  {footer_row}
</table>
</div>
""",
        unsafe_allow_html=True,
    )


def default_comparison_periods(company_id: int) -> tuple[tuple[int, int], tuple[int, int]]:
    """Останні два місяці з даними; якщо даних мало — попередній і поточний."""

    points: list[tuple[int, int]] = []
    for row in db.fetch_company_metrics(company_id):
        metric = db.metric_object(row)
        if metric.has_any_data:
            points.append((int(row["year"]), int(row["month"])))

    points = sorted(set(points))
    if len(points) >= 2:
        return points[-2], points[-1]
    if len(points) == 1:
        year, month = points[0]
        if month == 1:
            previous = (year - 1, 12)
        else:
            previous = (year, month - 1)
        return previous, (year, month)

    today = date.today()
    if today.month == 1:
        return (today.year - 1, 12), (today.year, 1)
    return (today.year, today.month - 1), (today.year, today.month)


# ---------------------------------------------------------------------------
# Графіки
# ---------------------------------------------------------------------------


def _apply_chart_layout(
    figure: go.Figure,
    *,
    height: int = 350,
    y_title: str = "Кількість",
    show_legend: bool = True,
    x_labels: Sequence[str] | None = None,
) -> None:
    figure.update_layout(
        template="plotly_dark",
        height=height,
        margin=dict(l=8, r=12, t=38 if show_legend else 24, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="Source Sans 3, Segoe UI, system-ui, sans-serif",
            color="#9fb2ca",
            size=12,
        ),
        hovermode="x unified",
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            bgcolor="rgba(0,0,0,0)",
            font=dict(color="#a9bbd2", size=11),
        ),
        hoverlabel=dict(
            bgcolor="#0f172a",
            bordercolor="#334155",
            font=dict(color="#e2e8f0", size=12),
        ),
    )
    figure.update_xaxes(
        type="category",
        showgrid=False,
        zeroline=False,
        tickfont=dict(color="#93a4bc", size=11),
        title=None,
    )
    figure.update_yaxes(
        title=dict(
            text=y_title,
            font=dict(color="#7f93ae", size=11),
        ),
        gridcolor="rgba(148, 163, 184, 0.11)",
        zeroline=False,
        tickfont=dict(color="#93a4bc", size=11),
        rangemode="tozero",
    )
    if x_labels:
        figure.update_xaxes(categoryorder="array", categoryarray=list(x_labels))


def _series_values(frame: pd.DataFrame, column: str) -> list[int | None]:
    return [
        None if is_missing(value) else int(value)
        for value in frame[column].tolist()
    ]


def make_dynamics_chart(frame: pd.DataFrame) -> go.Figure | None:
    specifications = (
        ("calls", "Нажали подзвонити", CHART_COLORS["calls"]),
        ("routes", "Побудували маршрут", CHART_COLORS["routes"]),
        ("website", "Перейшли на сайт", CHART_COLORS["website"]),
    )
    figure = go.Figure()
    month_labels = frame["label"].tolist()
    for column, label, color in specifications:
        values = _series_values(frame, column)
        if all(value is None for value in values):
            continue
        figure.add_trace(
            go.Scatter(
                x=frame["short_label"].tolist(),
                y=values,
                customdata=month_labels,
                mode="lines+markers",
                name=label,
                connectgaps=False,
                line=dict(color=color, width=2.6),
                marker=dict(
                    size=7,
                    color=color,
                    line=dict(width=1.5, color="#0b1220"),
                ),
                hovertemplate=(
                    "<b>%{fullData.name}</b><br>"
                    "%{customdata}: %{y:,.0f}<extra></extra>"
                ),
            )
        )
    if not figure.data:
        return None
    _apply_chart_layout(
        figure,
        height=360,
        y_title="Кількість",
        show_legend=True,
        x_labels=frame["short_label"].tolist(),
    )
    return figure


def make_total_interactions_chart(frame: pd.DataFrame) -> go.Figure | None:
    values = _series_values(frame, "total")
    if all(value is None for value in values):
        return None
    texts = ["" if value is None else format_int(value) for value in values]
    figure = go.Figure(
        go.Bar(
            x=frame["short_label"].tolist(),
            y=values,
            text=texts,
            textposition="outside",
            cliponaxis=False,
            textfont=dict(color="#9fb2ca", size=10),
            marker=dict(color="#38bdf8", opacity=0.88),
            hovertemplate="<b>%{x}</b><br>Разом взаємодій: %{y:,.0f}<extra></extra>",
            name="Разом взаємодій",
        )
    )
    _apply_chart_layout(
        figure,
        height=340,
        y_title="Взаємодії",
        show_legend=False,
        x_labels=frame["short_label"].tolist(),
    )
    numeric = [value for value in values if value is not None]
    maximum = max(numeric) if numeric else 0
    figure.update_yaxes(range=[0, maximum * 1.2 if maximum > 0 else 1])
    return figure


def make_photo_chart(frame: pd.DataFrame) -> go.Figure | None:
    values = _series_values(frame, "photo")
    if all(value is None for value in values):
        return None
    texts = ["" if value is None else format_int(value) for value in values]
    figure = go.Figure(
        go.Bar(
            x=frame["short_label"].tolist(),
            y=values,
            text=texts,
            textposition="outside",
            cliponaxis=False,
            textfont=dict(color="#9fb2ca", size=10),
            marker=dict(color="#fbbf24", opacity=0.88),
            hovertemplate="<b>%{x}</b><br>Перегляди фото: %{y:,.0f}<extra></extra>",
            name="Перегляди фото",
        )
    )
    _apply_chart_layout(
        figure,
        height=340,
        y_title="Перегляди фото",
        show_legend=False,
        x_labels=frame["short_label"].tolist(),
    )
    numeric = [value for value in values if value is not None]
    maximum = max(numeric) if numeric else 0
    figure.update_yaxes(range=[0, maximum * 1.2 if maximum > 0 else 1])
    return figure


def render_plotly(figure: go.Figure, key: str) -> None:
    st.plotly_chart(
        figure,
        theme=None,
        config=CHART_CONFIG,
        key=key,
        **stretch_kwargs(st.plotly_chart),
    )


def render_monthly_charts(
    frame: pd.DataFrame,
    notes: Sequence[tuple[int, str]],
    key_prefix: str,
) -> None:
    dynamics_tab, totals_tab, photo_tab = st.tabs(
        ["📈 Динаміка показників", "📊 Взаємодії", "🖼️ Перегляди фото"]
    )

    with dynamics_tab:
        dynamics = make_dynamics_chart(frame)
        if dynamics is None:
            st.info("Немає числових даних для графіка динаміки.")
        else:
            render_plotly(dynamics, f"{key_prefix}_dynamics")

    with totals_tab:
        totals = make_total_interactions_chart(frame)
        if totals is None:
            st.info("Немає даних про взаємодії: дзвінки, маршрути та переходи на сайт порожні.")
        else:
            render_plotly(totals, f"{key_prefix}_totals")

    with photo_tab:
        photo_figure = make_photo_chart(frame)
        if photo_figure is None:
            if notes:
                st.info(
                    "Числових переглядів фото за цей рік немає — є лише текстові примітки."
                )
            else:
                st.info("Перегляди фото за цей рік не заповнені.")
        else:
            render_plotly(photo_figure, f"{key_prefix}_photo")

        if notes:
            note_parts = " · ".join(
                f"{month_label(month)} — «{text}»" for month, text in notes
            )
            st.markdown(
                f'<div class="table-footnote">Текстові примітки (не включено до числового графіка): {esc(note_parts)}</div>',
                unsafe_allow_html=True,
            )


# ---------------------------------------------------------------------------
# Порівняння періодів
# ---------------------------------------------------------------------------


def _arrow(direction: str) -> str:
    return {"up": "▲ ", "down": "▼ "}.get(direction, "")


def _comparison_cell(display: str, numeric: int | None, row_key: str) -> str:
    if display == "—":
        return '<span class="na">—</span>'
    css_class = "photo-text" if row_key == "photo" and numeric is None else ""
    class_attr = f' class="{css_class}"' if css_class else ""
    return f"<span{class_attr}>{esc(display)}</span>"


def render_comparison_card(
    result: ComparisonResult,
    label_a: str,
    label_b: str,
) -> None:
    total = result.total
    outcome = result.outcome

    content = {
        "up": ("up", "↗", "Період Б ефективніший"),
        "from_zero": ("up", "↗", "Період Б ефективніший"),
        "down": ("down", "↘", "Період Б менш ефективний"),
        "flat": ("flat", "→", "Ефективність не змінилася"),
        "both_zero": ("flat", "•", "Обидва періоди без взаємодій"),
        "na": ("na", "!", "Недостатньо даних для порівняння"),
    }
    tone, icon, title = content[outcome]

    if outcome == "up":
        detail = (
            f"Загальна кількість взаємодій: {total.b_display} у періоді Б, "
            f"{total.a_display} у періоді А. Період Б переважає."
        )
    elif outcome == "down":
        detail = (
            f"Загальна кількість взаємодій: {total.b_display} у періоді Б, "
            f"{total.a_display} у періоді А. Період Б поступається."
        )
    elif outcome == "from_zero":
        detail = (
            f"Загальна кількість взаємодій: {total.b_display} у періоді Б, "
            f"0 у періоді А. База дорівнює нулю — відсоток не визначається."
        )
    elif outcome == "both_zero":
        detail = "В обох періодах 0 взаємодій. Відсоток не визначається."
    elif outcome == "flat":
        detail = (
            f"Загальна кількість взаємодій однакова: {total.a_display}. "
            "Змін немає."
        )
    else:
        if total.a_numeric is None and total.b_numeric is None:
            detail = "В обох періодах немає заповнених взаємодій (NULL)."
        else:
            detail = (
                "В одному з періодів бракує даних. "
                "Для розрахунку зміни потрібні значення в обох періодах."
            )

    st.markdown(
        f"""
<div class="compare-banner {tone}">
  <div class="banner-icon">{icon}</div>
  <div class="banner-copy">
    <div class="banner-kicker">{esc(label_a)} → {esc(label_b)}</div>
    <div class="banner-title">{esc(title)}</div>
    <div class="banner-text">{esc(detail)}</div>
  </div>
  <div class="banner-metrics">
    <div class="banner-metric-block">
      <div class="banner-metric-label">Різниця (Б − А)</div>
      <div class="banner-change">{esc(format_delta(total.delta))}</div>
    </div>
    <div class="banner-metric-block">
      <div class="banner-metric-label">Зміна</div>
      <div class="banner-percent">{esc(format_percent(total.percent))}</div>
    </div>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )


def render_comparison_table(
    result: ComparisonResult,
    label_a: str,
    label_b: str,
) -> None:
    body: list[str] = []
    for row in result.rows:
        a_cell = _comparison_cell(row.a_display, row.a_numeric, row.key)
        b_cell = _comparison_cell(row.b_display, row.b_numeric, row.key)

        if row.delta is None:
            delta_cell = '<span class="na">—</span>'
        else:
            delta_cell = (
                f'<span class="{row.direction}">'
                f"{_arrow(row.direction)}{esc(format_delta(row.delta))}</span>"
            )

        if row.percent is None:
            percent_cell = '<span class="na">—</span>'
        else:
            percent_direction = "flat" if abs(row.percent) < 0.05 else (
                "up" if row.percent > 0 else "down"
            )
            percent_cell = (
                f'<span class="{percent_direction}">'
                f"{_arrow(percent_direction)}{esc(format_percent(row.percent))}</span>"
            )

        row_class = ' class="total-row"' if row.key == "total" else ""
        body.append(
            f"<tr{row_class}>"
            f"<td>{esc(row.label)}</td>"
            f'<td class="num">{a_cell}</td>'
            f'<td class="num">{b_cell}</td>'
            f'<td class="num">{delta_cell}</td>'
            f'<td class="num">{percent_cell}</td>'
            "</tr>"
        )

    st.markdown(
        f"""
<div class="table-wrap">
<table class="compare-table">
  <thead>
    <tr>
      <th>Метрика</th>
      <th class="num">Період А<span class="th-sub">{esc(label_a)}</span></th>
      <th class="num">Період Б<span class="th-sub">{esc(label_b)}</span></th>
      <th class="num">Різниця (Б − А)</th>
      <th class="num">Зміна</th>
    </tr>
  </thead>
  <tbody>{''.join(body)}</tbody>
</table>
</div>
<div class="table-footnote">
  «—» у стовпці «Зміна» означає, що базове значення (Період А) дорівнює 0 або відсутнє —
  відсоток не розраховується, щоб уникнути ділення на нуль. «—» у стовпці «Різниця»
  означає, що одного з числових значень немає. Текстові примітки у «Переглядах фото»
  не враховуються в числових розрахунках.
</div>
""",
        unsafe_allow_html=True,
    )


def make_comparison_chart(
    result: ComparisonResult,
    label_a: str,
    label_b: str,
) -> go.Figure | None:
    mapping = (
        ("calls", "Дзвінки"),
        ("routes", "Маршрути"),
        ("website", "Сайт"),
        ("total", "Разом"),
    )
    rows = {row.key: row for row in result.rows}
    categories: list[str] = []
    values_a: list[int | None] = []
    values_b: list[int | None] = []

    for key, label in mapping:
        row = rows[key]
        categories.append(label)
        values_a.append(row.a_numeric)
        values_b.append(row.b_numeric)

    if all(value is None for value in values_a + values_b):
        return None

    figure = go.Figure()
    figure.add_trace(
        go.Bar(
            x=categories,
            y=values_a,
            name=f"Період А · {label_a}",
            marker=dict(color=CHART_COLORS["period_a"], opacity=0.9),
            text=[
                "" if value is None else format_int(value)
                for value in values_a
            ],
            textposition="outside",
            cliponaxis=False,
            textfont=dict(color="#aebfd4", size=10),
            hovertemplate="<b>%{x}</b><br>%{fullData.name}: %{y:,.0f}<extra></extra>",
        )
    )
    figure.add_trace(
        go.Bar(
            x=categories,
            y=values_b,
            name=f"Період Б · {label_b}",
            marker=dict(color=CHART_COLORS["period_b"], opacity=0.9),
            text=[
                "" if value is None else format_int(value)
                for value in values_b
            ],
            textposition="outside",
            cliponaxis=False,
            textfont=dict(color="#aebfd4", size=10),
            hovertemplate="<b>%{x}</b><br>%{fullData.name}: %{y:,.0f}<extra></extra>",
        )
    )
    figure.update_layout(
        barmode="group",
        bargap=0.32,
        bargroupgap=0.08,
    )
    _apply_chart_layout(
        figure,
        height=335,
        y_title="Кількість",
        show_legend=True,
        x_labels=categories,
    )
    numeric = [value for value in values_a + values_b if value is not None]
    maximum = max(numeric) if numeric else 0
    figure.update_yaxes(range=[0, maximum * 1.2 if maximum > 0 else 1])
    return figure


def render_period_notes(
    metric_a: Metric,
    metric_b: Metric,
    label_a: str,
    label_b: str,
) -> None:
    if not metric_a.note and not metric_b.note:
        return
    render_section("Коментарі до періодів")
    left, right = st.columns(2, gap="medium")
    with left:
        st.markdown(
            f"""
<div class="note-card">
  <div class="note-label">Період А · {esc(label_a)}</div>
  <div class="note-text">{esc(metric_a.note) if metric_a.note else "—"}</div>
</div>
""",
            unsafe_allow_html=True,
        )
    with right:
        st.markdown(
            f"""
<div class="note-card">
  <div class="note-label">Період Б · {esc(label_b)}</div>
  <div class="note-text">{esc(metric_b.note) if metric_b.note else "—"}</div>
</div>
""",
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------------------
# Сторінка «Огляд»
# ---------------------------------------------------------------------------


def render_overview(
    company: Mapping[str, Any],
    companies: Sequence[Mapping[str, Any]],
) -> None:
    company_id = int(company["id"])
    company_name = str(company["name"])

    render_hero(
        "Google Business Profile",
        "Панель огляду",
        "Помісячна динаміка, залученість клієнтів і зведення по всіх компаніях.",
        [company_name, "локальна аналітика"],
    )

    years = sorted({int(year) for year in db.list_years(company_id)})
    if not years:
        years = [date.today().year]
    year = int(
        safe_selectbox(
            "Рік для огляду",
            years,
            key=f"overview_year_{company_id}",
            index=len(years) - 1,
            format_func=str,
        )
    )

    records = db.fetch_year_metrics(company_id, year)
    metrics = [db.metric_object(records.get(month)) for month in range(1, 13)]
    stats = summarize_metrics(metrics)
    notes = text_photo_notes(records)
    updated_at = last_update(records)

    if stats["photo_note_count"] and stats["photo_sum"] is None:
        photo_hint = (
            f"{stats['photo_note_count']} "
            f"{plural_uk(stats['photo_note_count'], 'текстова примітка', 'текстові примітки', 'текстових приміток')} "
            "не враховано"
        )
    elif stats["photo_note_count"]:
        photo_hint = (
            f"числові значення · {stats['photo_note_count']} "
            f"{plural_uk(stats['photo_note_count'], 'примітка', 'примітки', 'приміток')} не враховано"
        )
    elif stats["photo_sum"] is None:
        photo_hint = "даних немає"
    else:
        photo_hint = "числові значення за рік"

    render_kpi_cards(
        [
            {
                "label": "Разом взаємодій",
                "value": format_int(stats["total"]),
                "hint": "дзвінки + маршрути + переходи на сайт",
                "tone": "cyan",
            },
            {
                "label": "Нажали подзвонити",
                "value": format_int(stats["calls"]),
                "hint": "за рік" if stats["calls"] is not None else "даних немає",
                "tone": "blue",
            },
            {
                "label": "Побудували маршрут",
                "value": format_int(stats["routes"]),
                "hint": "за рік" if stats["routes"] is not None else "даних немає",
                "tone": "violet",
            },
            {
                "label": "Перейшли на сайт",
                "value": format_int(stats["website"]),
                "hint": "за рік" if stats["website"] is not None else "даних немає",
                "tone": "green",
            },
            {
                "label": "Перегляди фото",
                "value": format_int(stats["photo_sum"]),
                "hint": photo_hint,
                "tone": "amber",
            },
        ]
    )

    caption_parts = [
        f"Заповнено місяців: <strong>{stats['active_months']} із 12</strong>",
        "NULL-значення не додаються до сум",
    ]
    if updated_at:
        caption_parts.append(f"Оновлено: {esc(format_timestamp(updated_at))}")
    st.markdown(
        '<div class="data-caption">' + " · ".join(caption_parts) + "</div>",
        unsafe_allow_html=True,
    )

    if stats["has_data"]:
        render_section(
            f"Динаміка за {year} рік",
            "Графіки побудовані лише за числовими значеннями. Місяці без даних "
            "показані як розриви, а текстові примітки до фото не потрапляють на числову шкалу.",
        )
        frame = monthly_series(records)
        render_monthly_charts(
            frame,
            notes,
            key_prefix=f"overview_{company_id}_{year}",
        )

        render_section(
            "Помісячні дані",
            f"Повна таблиця показників компанії «{company_name}» за {year} рік.",
        )
        overview_table = build_overview_year_dataframe(records)
        st.dataframe(
            overview_table,
            hide_index=True,
            height=470,
            column_config={
                "Місяць": st.column_config.TextColumn("Місяць"),
                "Дзвінки": st.column_config.NumberColumn("Дзвінки", format="%d"),
                "Маршрути": st.column_config.NumberColumn("Маршрути", format="%d"),
                "Перейшли на сайт": st.column_config.NumberColumn(
                    "Перейшли на сайт", format="%d"
                ),
                "Фото": st.column_config.TextColumn(
                    "Фото", help="Число або текстова примітка"
                ),
                "Коментар": st.column_config.TextColumn("Коментар", width="large"),
                "Взаємодії": st.column_config.NumberColumn(
                    "Взаємодії", format="%d", help="Дзвінки + маршрути + переходи на сайт"
                ),
            },
            **stretch_kwargs(st.dataframe),
        )
    else:
        st.info(
            f"Для компанії «{company_name}» за {year} рік ще немає даних. "
            "Перейдіть до розділу «Внесення даних» у боковому меню, щоб додати показники."
        )

    render_section(
        "Зведення по всіх компаніях",
        f"Загальні показники за {year} рік. У колонці «Фото» — лише числові значення; "
        "текстові примітки не додаються.",
    )
    summary_rows, footer = build_company_summary(companies, year)
    render_company_summary(summary_rows, footer, year)


# ---------------------------------------------------------------------------
# Сторінка «Порівняння місяців»
# ---------------------------------------------------------------------------


def render_comparison(company: Mapping[str, Any]) -> None:
    company_id = int(company["id"])
    company_name = str(company["name"])

    render_hero(
        "Google Business Profile",
        "Порівняння місяців",
        "Оберіть базовий період А та період Б, щоб побачити різницю в абсолютних "
        "значеннях, відсотках і загальній кількості взаємодій.",
        [company_name, "Період А → Період Б"],
    )

    years = comparison_year_choices(company_id)
    default_a, default_b = default_comparison_periods(company_id)
    for default_year in (default_a[0], default_b[0]):
        if default_year not in years:
            years.append(default_year)
    years = sorted(set(years))
    months = list(range(1, 13))

    with st.container(border=True):
        col_a, col_b = st.columns(2, gap="large")
        with col_a:
            st.markdown(
                """
<div class="period-head period-a">
  <span class="period-tag">Період А</span>
  <span class="period-role">база для порівняння</span>
</div>
""",
                unsafe_allow_html=True,
            )
            year_col, month_col = st.columns([1.1, 1], gap="small")
            with year_col:
                year_a = int(
                    safe_selectbox(
                        "Рік",
                        years,
                        key=f"cmp_a_year_{company_id}",
                        index=years.index(default_a[0]),
                        format_func=str,
                    )
                )
            with month_col:
                month_a = int(
                    safe_selectbox(
                        "Місяць",
                        months,
                        key=f"cmp_a_month_{company_id}",
                        index=default_a[1] - 1,
                        format_func=month_label,
                    )
                )

        with col_b:
            st.markdown(
                """
<div class="period-head period-b">
  <span class="period-tag">Період Б</span>
  <span class="period-role">порівнюємо з базою</span>
</div>
""",
                unsafe_allow_html=True,
            )
            year_col, month_col = st.columns([1.1, 1], gap="small")
            with year_col:
                year_b = int(
                    safe_selectbox(
                        "Рік",
                        years,
                        key=f"cmp_b_year_{company_id}",
                        index=years.index(default_b[0]),
                        format_func=str,
                    )
                )
            with month_col:
                month_b = int(
                    safe_selectbox(
                        "Місяць",
                        months,
                        key=f"cmp_b_month_{company_id}",
                        index=default_b[1] - 1,
                        format_func=month_label,
                    )
                )

    label_a = period_label(year_a, month_a)
    label_b = period_label(year_b, month_b)
    metric_a = db.metric_object(db.fetch_metric(company_id, year_a, month_a))
    metric_b = db.metric_object(db.fetch_metric(company_id, year_b, month_b))
    result = compare_periods(metric_a, metric_b)

    if label_a == label_b:
        st.info(
            "Обрано однакові періоди. Зміни будуть нульовими — виберіть інший "
            "місяць або рік для змістовного порівняння."
        )

    render_section("Результат порівняння")
    render_comparison_card(result, label_a, label_b)
    render_comparison_table(result, label_a, label_b)

    comparison_chart = make_comparison_chart(result, label_a, label_b)
    if comparison_chart is not None:
        render_section(
            "Наочне порівняння",
            "Сумарні значення показників у кожному періоді. Стовпці з відсутніми "
            "даними не будуються.",
        )
        render_plotly(
            comparison_chart,
            f"comparison_chart_{company_id}",
        )

    render_period_notes(metric_a, metric_b, label_a, label_b)


# ---------------------------------------------------------------------------
# Сторінка «Внесення даних»
# ---------------------------------------------------------------------------


def render_month_form(company_id: int, year: int) -> None:
    month_key = f"entry_month_{company_id}"
    month = int(
        safe_selectbox(
            "Місяць",
            list(range(1, 13)),
            key=month_key,
            index=date.today().month - 1,
            format_func=month_label,
        )
    )

    record = db.fetch_metric(company_id, year, month)
    metric = db.metric_object(record)
    version = str(record["updated_at"]) if record else "empty"
    period = period_label(year, month)

    if record is None:
        status = "Ще не заповнено. Заповніть потрібні поля й натисніть «Зберегти показники»."
    elif not metric.has_any_data:
        status = "Рядок уже існує, але всі поля порожні."
    else:
        status = "Дані за цей місяць уже є — форма показує збережені значення."
    if record and record.get("updated_at"):
        status += f" Оновлено: {format_timestamp(record['updated_at'])}."

    st.markdown(
        f'<div class="month-status"><strong>{esc(period)}</strong> · {esc(status)}</div>',
        unsafe_allow_html=True,
    )

    view_key = f"{company_id}_{year}_{month}_{version}"
    calls_key = f"form_calls_{view_key}"
    routes_key = f"form_routes_{view_key}"
    website_key = f"form_website_{view_key}"
    photo_key = f"form_photo_{view_key}"
    note_key = f"form_note_{view_key}"
    form_key = f"metric_form_{view_key}"

    with st.form(form_key):
        input_columns = st.columns([1, 1, 1, 1.18], gap="small")
        with input_columns[0]:
            calls = st.number_input(
                "Нажали подзвонити",
                min_value=0,
                step=1,
                value=metric.calls,
                format="%d",
                placeholder="Не заповнено",
                key=calls_key,
            )
        with input_columns[1]:
            routes = st.number_input(
                "Побудували маршрут",
                min_value=0,
                step=1,
                value=metric.routes,
                format="%d",
                placeholder="Не заповнено",
                key=routes_key,
            )
        with input_columns[2]:
            website = st.number_input(
                "Перейшли на сайт",
                min_value=0,
                step=1,
                value=metric.website,
                format="%d",
                placeholder="Не заповнено",
                key=website_key,
            )
        with input_columns[3]:
            photo = st.text_input(
                "Перегляди фото",
                value="" if metric.photo_views is None else str(metric.photo_views),
                placeholder="Число або текстова примітка",
                key=photo_key,
                help=(
                    "Введіть число, наприклад 120, або текстову примітку, "
                    "наприклад «нові фото поки не дивилися». Текст не впливає "
                    "на числові розрахунки."
                ),
            )

        note = st.text_area(
            "Коментар (необов'язково)",
            value=metric.note or "",
            placeholder="Наприклад: запустили рекламу або оновили фотографії",
            height=96,
            key=note_key,
        )
        submitted = st.form_submit_button(
            "💾 Зберегти показники",
            type="primary",
        )

    if submitted:
        try:
            db.upsert_metric(
                company_id,
                year,
                month,
                calls=calls,
                routes=routes,
                website=website,
                photo_views=photo,
                note=note,
            )
        except ValidationError as exc:
            st.error(str(exc))
        else:
            set_flash("success", f"Показники за {period} збережено.")
            entry_year_pending(company_id, year)
            st.rerun()

    st.markdown(
        '<div class="form-note">Порожнє числове поле зберігається як NULL (немає даних) '
        "та не додається до сум. Число в «Переглядах фото» бере участь у розрахунках, "
        "а текстова примітка — ні.</div>",
        unsafe_allow_html=True,
    )


def render_year_editor(company_id: int, year: int) -> None:
    records = db.fetch_year_metrics(company_id, year)
    revision = db.get_year_revision(company_id, year)
    frame = build_year_editor_dataframe(records)
    editor_key = f"year_editor_{company_id}_{year}_{revision}"

    st.markdown(
        f'<div class="small-caption">Редагування всіх 12 місяців за {year} рік. '
        "Порожнє числове поле = NULL. Після змін натисніть кнопку «Зберегти зміни». "
        "Перемикання способу редагування без збереження скине незбережені правки таблиці.</div>",
        unsafe_allow_html=True,
    )

    edited = st.data_editor(
        frame,
        key=editor_key,
        num_rows="fixed",
        hide_index=True,
        height=505,
        disabled=["Місяць"],
        column_config={
            "Місяць": st.column_config.TextColumn("Місяць", width="small"),
            "Нажали подзвонити": st.column_config.NumberColumn(
                "Нажали подзвонити",
                min_value=0,
                step=1,
                format="%d",
                width="medium",
                help="Ціле число або порожньо (NULL)",
            ),
            "Побудували маршрут": st.column_config.NumberColumn(
                "Побудували маршрут",
                min_value=0,
                step=1,
                format="%d",
                width="medium",
                help="Ціле число або порожньо (NULL)",
            ),
            "Перейшли на сайт": st.column_config.NumberColumn(
                "Перейшли на сайт",
                min_value=0,
                step=1,
                format="%d",
                width="medium",
                help="Ціле число або порожньо (NULL)",
            ),
            "Перегляди фото": st.column_config.TextColumn(
                "Перегляди фото",
                width="medium",
                help="Число, наприклад 120, або текстова примітка",
            ),
            "Коментар": st.column_config.TextColumn("Коментар", width="large"),
        },
        **stretch_kwargs(st.data_editor),
    )

    if st.button(
        "💾 Зберегти зміни за рік",
        type="primary",
        key=f"save_year_{company_id}_{year}_{revision}",
    ):
        rows: list[dict[str, Any]] = []
        for month, record in enumerate(edited.to_dict("records"), start=1):
            rows.append(
                {
                    "company_id": company_id,
                    "year": year,
                    "month": month,
                    "calls": record["Нажали подзвонити"],
                    "routes": record["Побудували маршрут"],
                    "website": record["Перейшли на сайт"],
                    "photo_views": record["Перегляди фото"],
                    "note": record["Коментар"],
                }
            )
        try:
            db.upsert_many_metrics(rows)
        except ValidationError as exc:
            st.error(f"Не вдалося зберегти зміни: {exc}")
        else:
            set_flash("success", f"Дані за {year} рік збережено.")
            entry_year_pending(company_id, year)
            st.rerun()


def render_data_entry(company: Mapping[str, Any]) -> None:
    company_id = int(company["id"])
    company_name = str(company["name"])

    render_hero(
        "Google Business Profile",
        "Внесення даних",
        "Заповнюйте показники за будь-який місяць і рік. Можна працювати з одним "
        "місяцем у швидкій формі або редагувати всі 12 місяців таблицею.",
        [company_name],
    )

    years = data_year_choices(company_id)
    year_options = [*years, YEAR_OTHER]
    year_generation_key = f"entry_year_generation_{company_id}"

    pending_year: int | None = None
    pending = st.session_state.pop("_entry_year_pending", None)
    if (
        pending is not None
        and int(pending.get("company_id", -1)) == company_id
        and int(pending["year"]) in years
    ):
        pending_year = int(pending["year"])
        # Новий ключ віджета гарантовано скидає попередній вибір року
        # й не залишає застарілого значення на клієнті.
        st.session_state[year_generation_key] = (
            int(st.session_state.get(year_generation_key, 0)) + 1
        )

    existing_years = db.list_years(company_id)
    if pending_year is not None:
        default_year = pending_year
    else:
        default_year = max(existing_years) if existing_years else date.today().year
    default_index = (
        year_options.index(default_year) if default_year in year_options else 0
    )
    year_generation = int(st.session_state.get(year_generation_key, 0))
    year_selector_key = f"entry_year_selector_{company_id}_{year_generation}"

    year_column, mode_column = st.columns([0.78, 2.22], gap="large")
    with year_column:
        year_choice = safe_selectbox(
            "Рік",
            year_options,
            key=year_selector_key,
            index=default_index,
            format_func=lambda value: YEAR_OTHER if value == YEAR_OTHER else str(value),
        )
        if year_choice == YEAR_OTHER:
            custom_year_key = f"entry_year_custom_{company_id}"
            year = int(
                st.number_input(
                    "Вкажіть рік",
                    min_value=YEAR_MIN,
                    max_value=YEAR_MAX,
                    step=1,
                    value=date.today().year,
                    key=custom_year_key,
                    help=f"Допустимий діапазон: {YEAR_MIN}–{YEAR_MAX}.",
                )
            )
        else:
            year = int(year_choice)

    mode_key = f"entry_mode_{company_id}"
    if mode_key in st.session_state and st.session_state[mode_key] not in (
        MODE_FORM,
        MODE_TABLE,
    ):
        st.session_state.pop(mode_key, None)

    with mode_column:
        mode = st.radio(
            "Спосіб редагування",
            [MODE_FORM, MODE_TABLE],
            horizontal=True,
            key=mode_key,
        )
        st.markdown(
            '<div class="small-caption">Форма зручна для одного місяця. '
            "Таблиця дозволяє швидко заповнити або перевірити весь рік.</div>",
            unsafe_allow_html=True,
        )

    if mode == MODE_FORM:
        render_month_form(company_id, year)
    else:
        render_year_editor(company_id, year)


# ---------------------------------------------------------------------------
# Сторінка «Компанії»
# ---------------------------------------------------------------------------


def render_companies(
    company: Mapping[str, Any],
    companies: Sequence[Mapping[str, Any]],
) -> None:
    active_id = int(company["id"])
    company_ids = [int(item["id"]) for item in companies]
    company_names = {int(item["id"]): str(item["name"]) for item in companies}

    render_hero(
        "Довідник компаній",
        "Компанії",
        "Додавайте нові компанії, перейменовуйте наявні або видаляйте їх разом "
        "із пов'язаними показниками. Початкові три компанії вже є в базі.",
        [
            f"{len(companies)} {plural_uk(len(companies), 'компанія', 'компанії', 'компаній')}",
            "назви унікальні без урахування регістру",
        ],
    )

    if st.session_state.get("manage_company_id") not in company_ids:
        st.session_state["manage_company_id"] = active_id
    pending_manage = st.session_state.pop("_pending_manage_company_id", None)
    if pending_manage in company_ids:
        st.session_state["manage_company_id"] = int(pending_manage)
        st.session_state["manage_selector_generation"] = (
            int(st.session_state.get("manage_selector_generation", 0)) + 1
        )

    render_section(
        "Список компаній",
        "Кількість записів показує, скільки місячних рядків зберігається для компанії.",
    )
    companies_table = pd.DataFrame(
        [
            {
                "Компанія": item["name"],
                "Місячних записів": int(item["months_count"]),
                "Років із даними": int(item["years_count"]),
                "Створено": format_timestamp(item.get("created_at")),
            }
            for item in companies
        ]
    )
    st.dataframe(
        companies_table,
        hide_index=True,
        height=min(230, 38 + 35 * len(companies)),
        column_config={
            "Місячних записів": st.column_config.NumberColumn(
                "Місячних записів", format="%d"
            ),
            "Років із даними": st.column_config.NumberColumn(
                "Років із даними", format="%d"
            ),
        },
        **stretch_kwargs(st.dataframe),
    )

    render_section(
        "Додати компанію",
        "Нова компанія одразу стане активною та з'явиться у списках вибору.",
    )
    add_nonce = int(st.session_state.get("_add_company_nonce", 0))
    with st.container(border=True):
        with st.form(f"add_company_form_{add_nonce}"):
            new_name = st.text_input(
                "Назва нової компанії",
                placeholder="Наприклад, OSK Aurinko Brno",
                key=f"new_company_name_{add_nonce}",
            )
            submitted = st.form_submit_button("➕ Додати компанію", type="primary")

        if submitted:
            try:
                new_company_id = db.add_company(new_name)
            except ValidationError as exc:
                st.error(str(exc))
            else:
                clean_name = " ".join(new_name.split())
                st.session_state["_pending_company_id"] = new_company_id
                st.session_state["_pending_manage_company_id"] = new_company_id
                st.session_state["_add_company_nonce"] = add_nonce + 1
                set_flash("success", f"Компанію «{clean_name}» додано.")
                st.rerun()

    render_section(
        "Редагування та видалення",
        "Оберіть компанію зі списку. Для видалення потрібно окремо підтвердити дію.",
    )
    manage_generation = int(st.session_state.get("manage_selector_generation", 0))
    manage_id = int(st.session_state["manage_company_id"])
    default_manage_index = (
        company_ids.index(manage_id) if manage_id in company_ids else 0
    )
    target_id = int(
        safe_selectbox(
            "Компанія для керування",
            company_ids,
            key=f"manage_company_selector_{manage_generation}",
            index=default_manage_index,
            format_func=lambda value: company_names.get(int(value), str(value)),
        )
    )
    st.session_state["manage_company_id"] = target_id
    target = next(item for item in companies if int(item["id"]) == target_id)
    target_years = db.list_years(target_id)
    years_text = ", ".join(str(year) for year in target_years) if target_years else "—"
    months_count = int(target["months_count"])

    with st.container(border=True):
        st.markdown(
            f"""
<div class="company-head">
  <span class="company-title">{esc(target["name"])}</span>
  <span class="company-chip">{months_count} {esc(plural_uk(months_count, "запис", "записи", "записів"))}</span>
  <span class="company-chip">Роки: {esc(years_text)}</span>
  <span class="company-chip">Створено: {esc(format_timestamp(target.get("created_at")))}</span>
</div>
""",
            unsafe_allow_html=True,
        )

        rename_column, delete_column = st.columns([1.3, 1], gap="large")
        with rename_column:
            st.markdown(
                '<div class="small-caption">Перейменування не впливає на збережені показники.</div>',
                unsafe_allow_html=True,
            )
            with st.form(f"rename_company_form_{target_id}"):
                new_name = st.text_input(
                    "Нова назва",
                    value=str(target["name"]),
                    key=f"rename_company_input_{target_id}",
                )
                rename_submitted = st.form_submit_button("Зберегти назву")

            if rename_submitted:
                try:
                    db.update_company(target_id, new_name)
                except ValidationError as exc:
                    st.error(str(exc))
                else:
                    # Перебудовуємо селектори, щоб у списках одразу з'явилася
                    # нова назва, а не закешований клієнтом старий підпис.
                    st.session_state["_pending_company_id"] = active_id
                    st.session_state["_pending_manage_company_id"] = target_id
                    set_flash(
                        "success",
                        f"Назву компанії збережено: «{' '.join(new_name.split())}».",
                    )
                    st.rerun()

        with delete_column:
            st.markdown(
                '<div class="danger-caption">Видалення компанії також видалить усі її '
                "показники за всі роки. Цю дію не можна скасувати.</div>",
                unsafe_allow_html=True,
            )
            if len(companies) <= 1:
                st.info(
                    "Це остання компанія в базі. Спочатку додайте іншу, "
                    "щоб мати змогу видалити цю."
                )
            else:
                confirmed = st.checkbox(
                    f"Підтверджую видалення «{target['name']}» та її показників",
                    key=f"delete_company_confirm_{target_id}",
                )
                delete_clicked = st.button(
                    "🗑 Видалити компанію",
                    key=f"delete_company_button_{target_id}",
                    disabled=not confirmed,
                    help="Видалить компанію та всі її місячні показники.",
                )
                if delete_clicked:
                    try:
                        deleted_name = db.delete_company(target_id)
                    except ValidationError as exc:
                        st.error(str(exc))
                    else:
                        remaining = db.list_companies()
                        remaining_ids = [int(item["id"]) for item in remaining]
                        next_active = (
                            active_id if active_id in remaining_ids else remaining_ids[0]
                        )
                        st.session_state["_pending_company_id"] = next_active
                        st.session_state["_pending_manage_company_id"] = remaining_ids[0]
                        set_flash(
                            "success",
                            f"Компанію «{deleted_name}» видалено разом із її показниками.",
                        )
                        st.rerun()


# ---------------------------------------------------------------------------
# Сторінка «Експорт та імпорт»
# ---------------------------------------------------------------------------


def render_export_import(
    company: Mapping[str, Any],
    companies: Sequence[Mapping[str, Any]],
) -> None:
    company_id = int(company["id"])
    company_name = str(company["name"])
    company_ids = [int(item["id"]) for item in companies]
    company_names = {int(item["id"]): str(item["name"]) for item in companies}

    if st.session_state.pop("_reset_import_ui", False):
        st.session_state["_import_nonce"] = (
            int(st.session_state.get("_import_nonce", 0)) + 1
        )
    import_nonce = int(st.session_state.get("_import_nonce", 0))

    render_hero(
        "Обмін даними",
        "Експорт та імпорт",
        "Завантажте таблицю у CSV або Excel, а також перенесіть дані з файлу "
        "того самого формату. Усі операції виконуються локально.",
        [company_name, "CSV · Excel (.xlsx)", "SQLite"],
    )

    render_section(
        "Експорт",
        "Оберіть компанію та рік. CSV має кодування UTF-8 із BOM і роздільник «;»; "
        "Excel містить аркуші «Дані» та «Зведення».",
    )
    company_options: list[int | None] = [None, *company_ids]
    year_options: list[int | None] = [None, *db.list_years()]

    with st.container(border=True):
        company_column, year_column = st.columns(2, gap="large")
        with company_column:
            export_company = safe_selectbox(
                "Компанія",
                company_options,
                key="export_company_filter",
                index=0,
                format_func=lambda value: (
                    "Усі компанії"
                    if value is None
                    else company_names.get(int(value), str(value))
                ),
            )
        with year_column:
            export_year = safe_selectbox(
                "Рік",
                year_options,
                key="export_year_filter",
                index=0,
                format_func=lambda value: "Усі роки" if value is None else str(value),
            )

    export_rows = db.fetch_export_rows(
        company_id=int(export_company) if export_company is not None else None,
        year=int(export_year) if export_year is not None else None,
    )

    if not export_rows:
        st.info(
            "За обраними фільтрами немає даних для експорту. Оберіть іншу компанію "
            "або рік."
        )
    else:
        data_frame = tr.build_export_dataframe(export_rows)
        summary_frame = tr.build_summary_dataframe(export_rows)
        csv_bytes = tr.make_csv_bytes(data_frame)
        xlsx_bytes = tr.make_xlsx_bytes(data_frame, summary_frame)

        base_name = f"gbp_stats_{date.today().isoformat()}"
        if export_company is not None:
            base_name += f"_company_{int(export_company)}"
        if export_year is not None:
            base_name += f"_{int(export_year)}"

        company_amount = len({int(row["company_id"]) for row in export_rows})
        st.markdown(
            f'<div class="data-caption">До експорту: <strong>{len(export_rows)}</strong> '
            f'{esc(plural_uk(len(export_rows), "рядок", "рядки", "рядків"))} · '
            f'<strong>{company_amount}</strong> '
            f'{esc(plural_uk(company_amount, "компанія", "компанії", "компаній"))}.</div>',
            unsafe_allow_html=True,
        )

        csv_column, xlsx_column = st.columns(2, gap="medium")
        with csv_column:
            st.download_button(
                "⬇️ Завантажити CSV",
                data=csv_bytes,
                file_name=f"{base_name}.csv",
                mime="text/csv; charset=utf-8",
                key="download_csv_button",
                **stretch_kwargs(st.download_button),
            )
        with xlsx_column:
            st.download_button(
                "⬇️ Завантажити Excel (.xlsx)",
                data=xlsx_bytes,
                file_name=f"{base_name}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                key="download_xlsx_button",
                type="primary",
                **stretch_kwargs(st.download_button),
            )

        st.markdown(
            '<div class="small-caption">У книзі Excel є аркуш «Дані» з усіма місяцями '
            "та аркуш «Зведення» із сумами по компаніях і роках.</div>",
            unsafe_allow_html=True,
        )

        with st.expander("Попередній перегляд даних", expanded=False):
            data_tab, summary_tab = st.tabs(["Дані", "Зведення"])
            with data_tab:
                st.dataframe(
                    export_preview_dataframe(data_frame.head(200)),
                    hide_index=True,
                    height=320,
                    column_config={
                        "Рік": st.column_config.NumberColumn("Рік", format="%d"),
                        "Нажали подзвонити": st.column_config.NumberColumn(
                            "Нажали подзвонити", format="%d"
                        ),
                        "Побудували маршрут": st.column_config.NumberColumn(
                            "Побудували маршрут", format="%d"
                        ),
                        "Перейшли на сайт": st.column_config.NumberColumn(
                            "Перейшли на сайт", format="%d"
                        ),
                    },
                    **stretch_kwargs(st.dataframe),
                )
                if len(data_frame) > 200:
                    st.caption(
                        f"Показано перші 200 рядків із {len(data_frame)}. "
                        "Файл експорту містить усі рядки."
                    )
            with summary_tab:
                st.dataframe(
                    summary_frame,
                    hide_index=True,
                    height=min(260, 80 + 36 * len(summary_frame)),
                    **stretch_kwargs(st.dataframe),
                )

    render_section(
        "Імпорт",
        "Завантажте CSV або Excel із тими самими 8 стовпцями. Імпорт оновлює записи "
        "за ключем «Компанія + Рік + Місяць»; наявні значення в цих рядках замінюються.",
    )

    required_columns = ", ".join(tr.EXPORT_COLUMNS)
    with st.container(border=True):
        st.markdown(
            f'<div class="small-caption">Потрібні стовпці: <strong>{esc(required_columns)}</strong>. '
            "Порожні клітинки означають NULL. Для «Переглядів фото» можна вказати "
            "число або текст. Дані за інші місяці не змінюються.</div>",
            unsafe_allow_html=True,
        )

        template_frame = pd.DataFrame(columns=list(tr.EXPORT_COLUMNS))
        template_bytes = tr.make_csv_bytes(template_frame)
        st.markdown(
            '<div class="small-caption">Перетягніть CSV або XLSX у поле нижче або '
            "натисніть «Обрати файл». Максимум 15 МБ.</div>",
            unsafe_allow_html=True,
        )
        uploaded_file = st.file_uploader(
            "Файл CSV або XLSX",
            type=["csv", "xlsx"],
            key=f"import_upload_{import_nonce}",
            help="Максимальний розмір файлу — 15 МБ.",
        )
        st.download_button(
            "⬇️ Шаблон CSV",
            data=template_bytes,
            file_name="gbp_import_template.csv",
            mime="text/csv; charset=utf-8",
            key=f"import_template_{import_nonce}",
        )

        if uploaded_file is not None:
            raw_bytes = uploaded_file.getvalue()
            file_signature = hashlib.sha1(raw_bytes).hexdigest()[:12]
            preview = None
            try:
                import_frame = tr.read_import_file(uploaded_file.name, raw_bytes)
                preview = tr.parse_import_dataframe(
                    import_frame,
                    company_names.values(),
                )
            except ValidationError as exc:
                st.error(str(exc))

            if preview is not None:
                st.markdown(
                    f"""
<div class="import-stats">
  <span class="import-stat">Рядків у файлі: {preview.total_rows}</span>
  <span class="import-stat good">Готові до імпорту: {preview.valid_rows}</span>
  <span class="import-stat {'bad' if preview.invalid_rows else ''}">Помилок: {preview.invalid_rows}</span>
</div>
""",
                    unsafe_allow_html=True,
                )

                create_missing = False
                if preview.unknown_companies:
                    unknown_text = ", ".join(f"«{name}»" for name in preview.unknown_companies)
                    st.warning(
                        f"У файлі є компанії, яких немає в базі: {unknown_text}."
                    )
                    create_missing = st.checkbox(
                        "Створити відсутні компанії з файлу",
                        value=False,
                        key=f"import_create_missing_{import_nonce}_{file_signature}",
                        help="Компанії буде створено з назвами, указаними у файлі.",
                    )

                if preview.errors:
                    st.error(
                        f"Знайдено рядків із помилками: {preview.invalid_rows}. "
                        "Імпорт заблоковано, доки помилки не буде виправлено."
                    )
                    with st.expander("Показати помилки", expanded=True):
                        lines = "\n".join(
                            f"- {esc(error)}" for error in preview.errors[:50]
                        )
                        st.markdown(lines)
                        if len(preview.errors) > 50:
                            st.caption(
                                f"Показано перші 50 помилок із {len(preview.errors)}."
                            )

                if preview.duplicates:
                    duplicates_text = ", ".join(
                        f"{name} — {MONTH_NAMES_BY_NUMBER[month]} {year}"
                        for name, year, month in preview.duplicates[:5]
                    )
                    if len(preview.duplicates) > 5:
                        duplicates_text += " …"
                    st.warning(
                        f"У файлі повторюються періоди ({len(preview.duplicates)}). "
                        f"Буде використано останній рядок для кожного періоду: {duplicates_text}."
                    )

                if preview.valid_rows:
                    with st.expander(
                        f"Попередній перегляд ({preview.valid_rows} рядків)",
                        expanded=False,
                    ):
                        preview_frame = tr.build_export_dataframe(preview.rows[:20])
                        st.dataframe(
                            export_preview_dataframe(preview_frame),
                            hide_index=True,
                            height=min(300, 80 + 35 * len(preview_frame)),
                            **stretch_kwargs(st.dataframe),
                        )
                        if preview.valid_rows > 20:
                            st.caption(
                                f"Показано перші 20 рядків із {preview.valid_rows}."
                            )

                can_import = (
                    preview.valid_rows > 0
                    and not preview.has_errors
                    and (not preview.unknown_companies or create_missing)
                )

                if preview.has_errors:
                    st.markdown(
                        '<div class="small-caption">Виправте помилки у файлі та '
                        "завантажте його знову.</div>",
                        unsafe_allow_html=True,
                    )
                elif preview.unknown_companies and not create_missing:
                    st.markdown(
                        '<div class="small-caption">Щоб продовжити, увімкніть створення '
                        "відсутніх компаній або додайте їх у розділі «Компанії».</div>",
                        unsafe_allow_html=True,
                    )

                confirmed = st.checkbox(
                    "Підтверджую імпорт: наявні показники за вказаними компаніями, "
                    "роками й місяцями буде замінено.",
                    key=f"import_confirm_{import_nonce}_{file_signature}",
                    disabled=not can_import,
                )
                import_label = "📥 Імпортувати"
                if preview.valid_rows:
                    import_label += (
                        f" {preview.valid_rows} "
                        f"{plural_uk(preview.valid_rows, 'рядок', 'рядки', 'рядків')}"
                    )
                import_clicked = st.button(
                    import_label,
                    type="primary",
                    disabled=not (can_import and confirmed),
                    key=f"import_button_{import_nonce}_{file_signature}",
                )

                if import_clicked:
                    try:
                        saved, created = db.import_metric_rows(
                            preview.rows,
                            create_missing_companies=create_missing,
                        )
                    except ValidationError as exc:
                        st.error(str(exc))
                    except Exception as exc:  # помилка SQLite або читання даних
                        st.error(f"Не вдалося імпортувати дані: {exc}")
                    else:
                        message = (
                            f"Імпорт завершено: {saved} "
                            f"{plural_uk(saved, 'рядок', 'рядки', 'рядків')}."
                        )
                        if created:
                            message += f" Створено компаній: {created}."
                        # Оновлюємо список компаній у боковій панелі.
                        st.session_state["_pending_company_id"] = company_id
                        set_flash("success", message)
                        st.session_state["_reset_import_ui"] = True
                        st.rerun()


# ---------------------------------------------------------------------------
# Бокова панель і запуск
# ---------------------------------------------------------------------------


def render_sidebar(companies: Sequence[Mapping[str, Any]]) -> str:
    company_ids = [int(item["id"]) for item in companies]
    company_names = {int(item["id"]): str(item["name"]) for item in companies}

    with st.sidebar:
        st.markdown(
            """
<div class="brand">
  <div class="brand-icon">📊</div>
  <div>
    <div class="brand-title">GBP Аналітика</div>
    <div class="brand-sub">Google Business Profile</div>
  </div>
</div>
""",
            unsafe_allow_html=True,
        )

        st.markdown('<div class="side-label">Активна компанія</div>', unsafe_allow_html=True)
        company_generation = int(st.session_state.get("company_selector_generation", 0))
        active_company_id = int(st.session_state.get("active_company_id", company_ids[0]))
        active_index = (
            company_ids.index(active_company_id)
            if active_company_id in company_ids
            else 0
        )
        selected_company = safe_selectbox(
            "Активна компанія",
            company_ids,
            key=f"company_selector_{company_generation}",
            index=active_index,
            format_func=lambda value: company_names.get(int(value), str(value)),
            label_visibility="collapsed",
        )
        if selected_company is not None:
            st.session_state["active_company_id"] = int(selected_company)

        st.markdown('<div class="side-rule"></div>', unsafe_allow_html=True)
        st.markdown('<div class="side-label">Навігація</div>', unsafe_allow_html=True)
        if "nav" in st.session_state and st.session_state["nav"] not in NAV_LABELS:
            st.session_state.pop("nav", None)
        page = st.radio(
            "Навігація",
            list(NAV_LABELS.keys()),
            format_func=lambda key: NAV_LABELS[key],
            key="nav",
            label_visibility="collapsed",
        )

        total_months = sum(int(item["months_count"]) for item in companies)
        st.markdown(
            f"""
<div class="side-footer">
  <div class="side-footer-title"><span class="meta-dot"></span>Локальний режим</div>
  Дані зберігаються лише на цьому комп'ютері у файлі SQLite.
  <div class="side-meta">
    {len(companies)} {esc(plural_uk(len(companies), "компанія", "компанії", "компаній"))} ·
    {total_months} {esc(plural_uk(total_months, "місячний запис", "місячні записи", "місячних записів"))}
  </div>
</div>
""",
            unsafe_allow_html=True,
        )

    return str(page) if page in NAV_LABELS else "overview"


def render_no_companies() -> None:
    render_hero(
        "Google Business Profile",
        "Немає компаній",
        "У локальній базі немає жодної компанії. Додайте першу, щоб почати роботу.",
        ["SQLite", "локальний режим"],
    )
    st.info("Створіть першу компанію — після цього з'явиться повний інтерфейс статистики.")
    with st.container(border=True):
        with st.form("bootstrap_company_form"):
            name = st.text_input("Назва компанії", placeholder="Наприклад, OSK Aurinko")
            submitted = st.form_submit_button("➕ Додати компанію", type="primary")
        if submitted:
            try:
                new_id = db.add_company(name)
            except ValidationError as exc:
                st.error(str(exc))
            else:
                set_flash("success", f"Компанію «{' '.join(name.split())}» додано.")
                st.session_state["_pending_company_id"] = new_id
                st.session_state["_pending_manage_company_id"] = new_id
                st.rerun()


def main() -> None:
    st.set_page_config(
        page_title=APP_TITLE,
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(_CSS, unsafe_allow_html=True)

    try:
        db.init_db()
    except Exception as exc:
        st.error(
            "Не вдалося ініціалізувати локальну базу даних. "
            f"Перевірте права на теку проєкту. Деталі: {exc}"
        )
        return

    companies = db.list_companies()
    if not companies:
        render_no_companies()
        return

    company_ids = [int(item["id"]) for item in companies]
    company_map = {int(item["id"]): item for item in companies}

    pending_company = st.session_state.pop("_pending_company_id", None)
    if pending_company in company_ids:
        st.session_state["active_company_id"] = int(pending_company)
        st.session_state["company_selector_generation"] = (
            int(st.session_state.get("company_selector_generation", 0)) + 1
        )
    elif st.session_state.get("active_company_id") not in company_ids:
        st.session_state["active_company_id"] = int(company_ids[0])
        st.session_state["company_selector_generation"] = (
            int(st.session_state.get("company_selector_generation", 0)) + 1
        )

    page = render_sidebar(companies)
    show_flash()

    active_id = int(st.session_state["active_company_id"])
    company = company_map[active_id]

    if page == "overview":
        render_overview(company, companies)
    elif page == "comparison":
        render_comparison(company)
    elif page == "entry":
        render_data_entry(company)
    elif page == "companies":
        render_companies(company, companies)
    elif page == "export":
        render_export_import(company, companies)
    else:
        render_overview(company, companies)

    st.markdown(
        f"""
<div class="app-footer">
  <span>Дані зберігаються локально · SQLite · без хмарних сервісів</span>
  <span>Google Business Profile · {date.today():%d.%m.%Y}</span>
</div>
""",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
