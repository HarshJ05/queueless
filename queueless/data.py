"""Load and clean the bakery sales data.

Source: "French Bakery Daily Sales" (Kaggle, Matthieu Gimbert), a real bakery's
till records from Jan 2021 to Sep 2022. Each row is one line on a receipt:
date, time (to the minute), receipt (ticket) number, item, quantity, unit price.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "bakerysales.csv"

# Till entries that are not real items (placeholders and miscellaneous keys).
NON_ITEMS = {".", "DIVERS PATISSERIE", "DIVERS CONFISERIE", "DIVERS BOULANGERIE", "DIVERS VIENNOISERIE",
             "DIVERS SANDWICHS", "DIVERS BOISSONS"}


def parse_price(s: pd.Series) -> pd.Series:
    """'1,20 €' -> 1.20"""
    return (s.astype(str).str.replace("€", "", regex=False).str.replace(",", ".", regex=False)
            .str.strip().astype(float))


def load_lines(path: str | Path = DATA_PATH) -> pd.DataFrame:
    """Return one row per sold receipt line, cleaned.

    Drops refunds (quantity <= 0), zero-price lines and non-item till keys.
    Adds: dt (timestamp), date, price (float), revenue.
    """
    raw = pd.read_csv(path, index_col=0)
    return clean_lines(raw)


def clean_lines(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.rename(columns={"Quantity": "quantity", "ticket_number": "ticket"}).copy()
    df["price"] = parse_price(df["unit_price"])
    df["article"] = df["article"].astype(str).str.strip()
    keep = (df["quantity"] > 0) & (df["price"] > 0) & (~df["article"].isin(NON_ITEMS))
    df = df[keep].copy()
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"])
    df["date"] = df["dt"].dt.normalize()
    df["ticket"] = df["ticket"].astype("int64")
    df["revenue"] = df["quantity"] * df["price"]
    return df[["dt", "date", "ticket", "article", "quantity", "price", "revenue"]].reset_index(drop=True)


def tickets(lines: pd.DataFrame) -> pd.DataFrame:
    """One row per receipt (= one customer order at the counter)."""
    t = lines.groupby("ticket").agg(dt=("dt", "first"), lines=("article", "size"),
                                     units=("quantity", "sum"), revenue=("revenue", "sum"))
    t["date"] = t["dt"].dt.normalize()
    return t.sort_values("dt").reset_index()
