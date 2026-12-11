<div align="center">

# 💳 OFX Viewer

**A lightweight, zero-dependency desktop app for reading, inspecting, and exporting `.ofx` and `.qfx` financial statements.**

![Python Version](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/Dependencies-Zero-2EA44F?style=for-the-badge)
![GUI](https://img.shields.io/badge/GUI-Tkinter-blueviolet?style=for-the-badge)
![Formats](https://img.shields.io/badge/Formats-OFX%20v1%20%7C%20OFX%20v2%20%7C%20QFX-orange?style=for-the-badge)
![License](https://img.shields.io/badge/License-MIT-lightgrey?style=for-the-badge)

[Features](#-features) • [Preview](#-preview) • [Quick Start](#-quick-start) • [Usage](#-usage) • [Supported Formats](#-supported-formats)

</div>

---

## ✨ Features

- **🚀 Zero External Dependencies** — Built 100% with the Python standard library (`tkinter`, `decimal`, `csv`, `re`, `html`). No `pip install` required.
- **📄 Universal OFX Support** — Parses both legacy **OFX v1 (SGML)** and modern **OFX v2 (XML)** files, plus Quicken **`.qfx`** exports.
- **🌐 Smart Encoding Detection** — Automatically detects `UTF-8`, `Windows-1252`, and `ISO-8859-1` headers without crashing on special characters.
- **🏦 Multi-Account Ready** — Includes an account switcher dropdown when a single file contains multiple statements (e.g., checking + savings or credit cards).
- **📊 Instant Statement Summary** — Displays Account/Bank IDs, Statement Period, Ledger & Available Balances, Transaction Count, Total Credits, Total Debits, and Net Change using exact `Decimal` arithmetic.
- **🔍 Live Search & Filtering** — Filter transactions instantly by keyword across dates, payees, memos, amounts, or `FITID`, or toggle between **All**, **Credits**, and **Debits**.
- **↕️ Smart Column Sorting** — Click any column header to sort chronologically by date, numerically by amount, or alphabetically by text.
- **🔎 Transaction Inspector** — Double-click any transaction row to inspect all parsed fields (including Check #, Ref #, and any extra tags).
- **📥 One-Click CSV Export** — Export your currently filtered transaction view straight to a clean `.csv` file.

---

## 🖥️ Preview

```text
+-----------------------------------------------------------------------------------+
| [Open OFX File...] [Export CSV...]  statement.ofx     Account: [Bank (CHECKING) v]|
+-----------------------------------------------------------------------------------+
| Statement Summary                                                                 |
|  Account: 123456 / 987654 (CHECKING)   Period: 2026-11-01 to 2026-11-30           |
|  Ledger Bal: USD 4,250.00              Available Bal: USD 4,180.00                |
|  Transactions: 42   Total Credits: USD 5,200.00   Total Debits: USD -950.00       |
+-----------------------------------------------------------------------------------+
| Search: [ coffee_____________ ]   Show: (*) All  ( ) Credits  ( ) Debits  [Clear] |
+-----------------------------------------------------------------------------------+
| Date        | Type   | Name / Payee      | Memo           |     Amount | FITID    |
|-------------+--------+-------------------+----------------+------------+----------|
| 2026-11-28  | DEBIT  | CORNER COFFEE     | Card Purchase  |      -4.50 | 20261101 |
| 2026-11-25  | CREDIT | ACME CORP PAYROLL | Direct Deposit |  +2,600.00 | 20261102 |
+-----------------------------------------------------------------------------------+