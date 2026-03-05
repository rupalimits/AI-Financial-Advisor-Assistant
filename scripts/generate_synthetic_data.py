#!/usr/bin/env python3
"""
Generate synthetic client portfolio PDFs using Faker.
Simulates realistic advisor documents for demo/testing.
Usage: python scripts/generate_synthetic_data.py
"""

import random
from pathlib import Path
from datetime import datetime, timedelta

from faker import Faker

fake = Faker()
OUTPUT_DIR = Path(__file__).parent.parent / "data" / "synthetic"

# Try to use reportlab for nice PDFs, fall back to plain text
try:
    from reportlab.lib.pagesizes import LETTER
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib import colors
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False
    print("⚠️  reportlab not installed. Generating .txt files instead. Run: pip install reportlab")

ASSET_CLASSES = ["Equities", "Fixed Income", "Real Estate", "Commodities", "Cash & Equivalents", "Alternatives"]
RISK_LEVELS = ["Conservative", "Moderate", "Moderately Aggressive", "Aggressive"]
SECTORS = ["Technology", "Healthcare", "Financials", "Energy", "Consumer Discretionary", "Utilities", "Industrials"]


def generate_portfolio(client_num: int) -> dict:
    """Generate a fake client portfolio dataset."""
    name = fake.name()
    total_aum = random.uniform(500_000, 15_000_000)
    risk_level = random.choice(RISK_LEVELS)
    inception = fake.date_between(start_date="-10y", end_date="-1y")

    # Asset allocation
    weights = [random.random() for _ in ASSET_CLASSES]
    total_w = sum(weights)
    allocation = {ac: round((w / total_w) * 100, 1) for ac, w in zip(ASSET_CLASSES, weights)}

    # Top holdings
    holdings = []
    for _ in range(random.randint(8, 15)):
        ticker = fake.lexify("????").upper()
        sector = random.choice(SECTORS)
        value = random.uniform(20_000, total_aum * 0.15)
        holdings.append({
            "ticker": ticker,
            "company": fake.company(),
            "sector": sector,
            "value": round(value, 2),
            "weight_pct": round((value / total_aum) * 100, 2),
            "ytd_return": round(random.uniform(-15.0, 35.0), 2),
        })
    holdings.sort(key=lambda x: x["value"], reverse=True)

    # Performance
    ytd = round(random.uniform(-8.0, 24.0), 2)
    benchmark_ytd = round(random.uniform(-5.0, 20.0), 2)
    alpha = round(ytd - benchmark_ytd, 2)

    return {
        "client_name": name,
        "client_id": f"CLI-{client_num:04d}",
        "advisor": fake.name(),
        "risk_profile": risk_level,
        "total_aum": total_aum,
        "inception_date": inception.strftime("%B %d, %Y"),
        "report_date": datetime.now().strftime("%B %d, %Y"),
        "allocation": allocation,
        "holdings": holdings[:10],
        "performance": {
            "ytd_return": ytd,
            "benchmark_ytd": benchmark_ytd,
            "alpha": alpha,
            "sharpe_ratio": round(random.uniform(0.4, 2.2), 2),
            "max_drawdown": round(random.uniform(-18.0, -2.0), 2),
            "volatility": round(random.uniform(5.0, 22.0), 2),
        },
        "notes": fake.paragraph(nb_sentences=4),
    }


def write_txt_portfolio(portfolio: dict, output_path: Path):
    """Write portfolio as formatted text file."""
    p = portfolio
    lines = [
        f"CLIENT PORTFOLIO REPORT",
        f"{'=' * 60}",
        f"Client: {p['client_name']}  (ID: {p['client_id']})",
        f"Advisor: {p['advisor']}",
        f"Report Date: {p['report_date']}",
        f"Inception Date: {p['inception_date']}",
        f"Risk Profile: {p['risk_profile']}",
        f"Total AUM: ${p['total_aum']:,.2f}",
        "",
        "ASSET ALLOCATION",
        "-" * 40,
    ]
    for asset, weight in p["allocation"].items():
        lines.append(f"  {asset:<30} {weight:>6.1f}%")

    lines += ["", "PERFORMANCE SUMMARY", "-" * 40]
    perf = p["performance"]
    lines += [
        f"  YTD Return:          {perf['ytd_return']:>8.2f}%",
        f"  Benchmark YTD:       {perf['benchmark_ytd']:>8.2f}%",
        f"  Alpha:               {perf['alpha']:>8.2f}%",
        f"  Sharpe Ratio:        {perf['sharpe_ratio']:>8.2f}",
        f"  Max Drawdown:        {perf['max_drawdown']:>8.2f}%",
        f"  Annualized Volatility:{perf['volatility']:>7.2f}%",
        "",
        "TOP HOLDINGS",
        "-" * 60,
        f"  {'Ticker':<8} {'Company':<30} {'Sector':<20} {'Value':>12} {'YTD%':>7}",
        f"  {'-'*8} {'-'*30} {'-'*20} {'-'*12} {'-'*7}",
    ]
    for h in p["holdings"]:
        lines.append(
            f"  {h['ticker']:<8} {h['company'][:28]:<30} {h['sector']:<20} ${h['value']:>10,.0f} {h['ytd_return']:>6.1f}%"
        )

    lines += ["", "ADVISOR NOTES", "-" * 40, p["notes"], ""]

    output_path.write_text("\n".join(lines), encoding="utf-8")


def generate_all_portfolios(count: int = 15):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Generating {count} synthetic client portfolios...")

    for i in range(1, count + 1):
        portfolio = generate_portfolio(i)
        ext = ".txt"
        filename = f"portfolio_{portfolio['client_id']}_{portfolio['client_name'].replace(' ', '_')}{ext}"
        output_path = OUTPUT_DIR / filename

        write_txt_portfolio(portfolio, output_path)
        print(f"  ✅ {filename}")

    print(f"\n✅ {count} portfolios saved to: {OUTPUT_DIR}")


if __name__ == "__main__":
    generate_all_portfolios(count=15)

