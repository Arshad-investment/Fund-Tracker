"""Quick checks for scripts/update_returns.py. Run: python tests/test_returns.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from update_returns import fund_returns  # noqa: E402


def check(name, got, want):
    if got != want:
        print(f"FAIL {name}: got {got!r}, want {want!r}")
        sys.exit(1)
    print(f"OK   {name}")


series = [("2025-11-27", 100.0), ("2025-12-31", 110.0), ("2026-06-30", 115.0), ("2026-11-27", 121.0)]
r = fund_returns(series)
check("YTD from 31 Dec", (r["ytd_pct"], r["ytd_from"]), (10.0, "2025-12-31"))
check("1 yr from same date a year earlier", (r["y1_pct"], r["y1_from"]), (21.0, "2025-11-27"))
check("as-of date is the latest price", r["asof"], "2026-11-27")

# Year-end price on a Friday before 31 Dec still counts; a price weeks earlier does not.
r = fund_returns([("2025-12-26", 50.0), ("2026-03-02", 55.0)])
check("year-end price a few days early", r["ytd_pct"], 10.0)
r = fund_returns([("2025-11-01", 50.0), ("2026-03-02", 55.0)])
check("no year-end price nearby -> no YTD", r["ytd_pct"], None)

# Not enough history for 1 yr.
r = fund_returns([("2026-05-01", 10.0), ("2026-11-27", 11.0)])
check("short history -> no 1 yr", r["y1_pct"], None)

check("empty series", fund_returns([]), None)
print("All return checks passed")
