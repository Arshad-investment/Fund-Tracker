"""Work out each fund's year-to-date and 1-year return from its daily prices.

Run by the GitHub Action after update_prices.py and update_history.py. Reads
data/history.csv and writes data/returns.json, which the website uses in place of the
hand-typed factsheet figures in data/funds.json. 5-year returns still come from
factsheets, because the price history only goes back about a year.

How it works
- Returns are NAV to NAV in the share class's own currency. For accumulating share
  classes (almost all of the 28) that is the total return, with income reinvested.
- YTD compares the latest NAV with the last NAV on or before 31 December of the year before.
- 1 yr compares the latest NAV with the last NAV on or before the same date a year earlier.
- A return is left out (the site then keeps the factsheet figure) when there is no
  starting price within a few days of the date it should start from.
"""

from __future__ import annotations

import csv
import json
import sys
from bisect import bisect_right
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "data" / "history.csv"
OUT = ROOT / "data" / "returns.json"
YTD_SLACK_DAYS = 10  # the year-end price may be up to this many days before 31 Dec
Y1_SLACK_DAYS = 7    # the year-ago price may be up to this many days before the anniversary


def load_history(path: Path) -> dict[int, list[tuple[str, float]]]:
    """{fund no: [(YYYY-MM-DD, nav), ...]} sorted by date, one price per date (the last one listed)."""
    by_fund: dict[int, dict[str, float]] = {}
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                nav = float(r["nav"])
                no = int(r["no"])
                date.fromisoformat(r["date"])
            except (TypeError, ValueError, KeyError):
                continue
            if nav > 0:
                by_fund.setdefault(no, {})[r["date"]] = nav
    return {no: sorted(d.items()) for no, d in by_fund.items()}


def price_on_or_before(series: list[tuple[str, float]], day: date) -> tuple[str, float] | None:
    dates = [d for d, _ in series]
    i = bisect_right(dates, day.isoformat()) - 1
    return series[i] if i >= 0 else None


def pct(new: float, old: float) -> float:
    v = round((new / old - 1) * 100, 1)
    return 0.0 if v == 0 else v  # avoid "-0.0"


def fund_returns(series: list[tuple[str, float]]) -> dict | None:
    if not series:
        return None
    last_day, last_nav = series[-1]
    last = date.fromisoformat(last_day)
    out: dict = {"asof": last_day, "nav": last_nav, "ytd_pct": None, "ytd_from": None, "y1_pct": None, "y1_from": None}

    year_end = date(last.year - 1, 12, 31)
    base = price_on_or_before(series, year_end)
    if base and (year_end - date.fromisoformat(base[0])).days <= YTD_SLACK_DAYS:
        out["ytd_pct"], out["ytd_from"] = pct(last_nav, base[1]), base[0]

    try:
        year_ago = last.replace(year=last.year - 1)
    except ValueError:  # 29 February
        year_ago = last - timedelta(days=365)
    base = price_on_or_before(series, year_ago)
    if base and (year_ago - date.fromisoformat(base[0])).days <= Y1_SLACK_DAYS:
        out["y1_pct"], out["y1_from"] = pct(last_nav, base[1]), base[0]

    return out


def main() -> int:
    history = load_history(HISTORY)
    returns, report = {}, []
    for no in sorted(history):
        r = fund_returns(history[no])
        if r is None:
            continue
        returns[str(no)] = r
        report.append(f"{no:>2}  to {r['asof']}  YTD {r['ytd_pct']}  1 yr {r['y1_pct']}")
    OUT.write_text(json.dumps({
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "method": "NAV to NAV in the share-class currency, from data/history.csv",
        "returns": returns,
    }, indent=1) + "\n", encoding="utf-8")
    print("\n".join(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
