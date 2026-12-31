"""Day-ahead price feed (EnergyZero public API) for a Budget Thuis dynamic contract."""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import httpx

URL = "https://public.api.energyzero.nl/public/v1/prices"
_cache: dict[str, Any] = {"at": 0.0, "key": None, "slots": []}


async def fetch_slots(tz_name: str, markup: float, ttl: int = 600) -> list[dict]:
    """Return 15-minute slots [{start: ISO UTC, price: EUR/kWh incl. VAT + supplier markup}]."""
    tz = ZoneInfo(tz_name)
    today = datetime.now(tz).date()
    key = (today.isoformat(), round(markup, 5))
    if _cache["key"] == key and time.time() - _cache["at"] < ttl:
        return _cache["slots"]
    slots: dict[str, float] = {}
    async with httpx.AsyncClient(timeout=15) as client:
        for day in (today, today + timedelta(days=1)):
            r = await client.get(URL, params={
                "energyType": "ENERGY_TYPE_ELECTRICITY",
                "date": day.strftime("%d-%m-%Y"),
                "interval": "INTERVAL_QUARTER",
            })
            if r.status_code != 200:
                continue
            for row in r.json().get("base_with_vat", []):
                slots[row["start"]] = float(row["price"]["value"]) + markup
    out = [{"start": k, "price": round(v, 5)} for k, v in sorted(slots.items())]
    if out:
        _cache.update(at=time.time(), key=key, slots=out)
    return out or _cache["slots"]


def parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)
