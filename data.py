"""Synthetic ad-performance data. Deterministic (fixed seed), invented numbers, no real company data."""
import random
from datetime import date, timedelta

CHANNELS = ["search", "social", "display", "video", "email"]
START, END = date(2026, 9, 1), date(2026, 12, 14)
TODAY = date(2026, 12, 15)

_BASE = {  # daily cost USD, ctr, conv rate, revenue per conversion
    "search": (1800, 0.045, 0.060, 95), "social": (1200, 0.012, 0.025, 70),
    "display": (900, 0.004, 0.010, 60), "video": (1500, 0.008, 0.015, 80),
    "email": (150, 0.030, 0.040, 85),
}

def build():
    rng = random.Random(42)
    rows, d = [], START
    while d <= END:
        for ch in CHANNELS:
            cost_usd, ctr, cvr, rpc = _BASE[ch]
            cost = cost_usd * rng.uniform(0.7, 1.3)
            impressions = int(cost * rng.uniform(80, 140))
            clicks = int(impressions * ctr * rng.uniform(0.8, 1.2))
            conv = int(clicks * cvr * rng.uniform(0.7, 1.3))
            rows.append({"date": d.isoformat(), "channel": ch, "impressions": impressions, "clicks": clicks,
                         "cost_cents": int(round(cost * 100)), "conversions": conv,
                         "revenue_usd": round(conv * rpc * rng.uniform(0.9, 1.1), 2)})
        d += timedelta(days=1)
    return rows

ROWS = build()

def select(channel=None, start=None, end=None):
    return [r for r in ROWS if (channel is None or r["channel"] == channel)
            and (start is None or r["date"] >= start) and (end is None or r["date"] <= end)]

def totals(rows):
    t = {k: sum(r[k] for r in rows) for k in ("impressions", "clicks", "cost_cents", "conversions", "revenue_usd")}
    cost = t["cost_cents"] / 100
    return {"rows": len(rows), "impressions": t["impressions"], "clicks": t["clicks"], "cost_usd": round(cost, 2),
            "conversions": t["conversions"], "revenue_usd": round(t["revenue_usd"], 2),
            "ctr": round(t["clicks"] / t["impressions"], 5) if t["impressions"] else None,
            "roas": round(t["revenue_usd"] / cost, 3) if cost else None}
