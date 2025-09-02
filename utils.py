# utils.py
import os, io, datetime
import pandas as pd

def money(v, currency="GHS"):
    try:
        return f"{currency} {float(v):,.2f}"
    except Exception:
        return f"{currency} 0.00"

def to_excel(df: pd.DataFrame, filename: str):
    os.makedirs("reports", exist_ok=True)
    path = os.path.join("reports", filename)
    df.to_excel(path, index=False)
    return path

def compute_totals(items, vat_percent: float, covid_percent: float):
    subtotal = sum((it["quantity"] * it["unit_price"]) for it in items)
    vat_amount = round(subtotal * (vat_percent / 100.0), 2)
    covid_amount = round(subtotal * (covid_percent / 100.0), 2)
    total = round(subtotal + vat_amount + covid_amount, 2)
    return subtotal, vat_amount, covid_amount, total

def today_str():
    return datetime.date.today().isoformat()

def add_days_str(date_str, days):
    d = datetime.date.fromisoformat(date_str)
    return (d + datetime.timedelta(days=days)).isoformat()
