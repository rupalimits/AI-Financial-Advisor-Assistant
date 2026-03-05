#!/usr/bin/env python3
"""
Download SEC EDGAR 10-K filings for major financial companies.
Usage: python scripts/download_sec_filings.py
"""

import os
from pathlib import Path

from sec_edgar_downloader import Downloader

# Target companies — ticker : company name
TICKERS = {
    "JPM": "JPMorgan Chase",
    "GS": "Goldman Sachs",
    "BAC": "Bank of America",
    "MS": "Morgan Stanley",
    "AAPL": "Apple Inc",
    "MSFT": "Microsoft",
    "BRK-B": "Berkshire Hathaway",
}

OUTPUT_DIR = Path(__file__).parent.parent / "data" / "raw" / "sec_filings"


def download_filings():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    dl = Downloader(
        company_name="RAGFinance Research",
        email_address="research@ragfinance.local",
        save_path=str(OUTPUT_DIR),
    )

    for ticker, name in TICKERS.items():
        print(f"\n📥 Downloading 10-K for {name} ({ticker})...")
        try:
            # Download last 2 annual reports
            dl.get("10-K", ticker, limit=2, download_details=True)
            print(f"  ✅ {ticker} done")
        except Exception as e:
            print(f"  ❌ {ticker} failed: {e}")

    print(f"\n✅ All downloads complete. Files saved to: {OUTPUT_DIR}")


if __name__ == "__main__":
    download_filings()

