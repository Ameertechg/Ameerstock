# Ameer Stock

[![Tests](https://github.com/Ameertechg/Ameerstock/actions/workflows/tests.yml/badge.svg)](https://github.com/Ameertechg/Ameerstock/actions/workflows/tests.yml)

A small-business inventory and sales application built with Python, Streamlit and SQLite. Register products, track stock movements, and review sales and gross profit from one dashboard.

## Preview

![Ameer Stock dashboard with fictional inventory](docs/dashboard.jpg)

![Sales and stock reports](docs/reports.jpg)

## Live demo

[Open the Ameer Stock live demo](https://ameerstock.streamlit.app/)

The `demo.py` entry point starts a separate temporary workspace for each visitor with fictional inventory. To host it on Streamlit Community Cloud, select this repository, branch `main`, and main file `demo.py`.

Run the demo locally with `python -m streamlit run demo.py`.

## Features

- Search inventory and identify low-stock products
- Register and edit products with purchase and selling prices
- Record sales and restocks with transaction history
- Calculate gross profit using moving weighted-average purchase costs
- View sales summaries and download activity or sales as CSV
- Configure the low-stock threshold

## Getting started

Use Python 3.13 or a compatible recent Python version.

```bash
git clone https://github.com/Ameertechg/Ameerstock.git
cd Ameerstock
python -m venv .venv
```

Activate the environment on Windows PowerShell with

```powershell
.\.venv\Scripts\Activate.ps1
```

On macOS or Linux use

```bash
source .venv/bin/activate
```

Install dependencies and start the app.

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Streamlit will show the local address in your terminal. The app creates its SQLite database beside the source files on first run.

## How profit is calculated

Gross profit is the selling price minus the recorded average purchase cost, multiplied by the quantity sold. Restocks update the moving weighted-average cost when both costs are known. Sales retain their cost and profit at the time they are recorded. Sales with unknown costs are excluded from tracked gross profit. Operating expenses are excluded.

## Project structure

```text
Ameerstock/
├── app.py                   Streamlit interface
├── stock_store.py           SQLite operations and cost calculations
├── test_stock_store.py      Database and calculation tests
├── requirements.txt         Python dependencies
└── .github/workflows/       Automated tests
```

## Tests

```bash
python -m unittest -v test_stock_store
```

Tests use temporary databases. The local inventory database is excluded from Git.

## Scope

This version is designed for local, single-business use. It does not include user accounts, shared hosting, or expense accounting.

