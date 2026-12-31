"""Rough solar yield forecast from Open-Meteo shortwave radiation."""
from __future__ import annotations

from datetime import datetime
from typing import Any

import httpx

PERFORMANCE_RATIO = 0.75


async def solar_kwh(lat: float, lon: float, kwp: float, tz: str, now: datetime) -> dict[str, Any]:
    """Estimate kWh for the next production day (today before 12:00, otherwise tomorrow)."""
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get("https://api.open-meteo.com/v1/forecast", params={
                "latitude": lat, "longitude": lon, "daily": "shortwave_radiation_sum",
                "timezone": tz, "forecast_days": 2,
            })
        r.raise_for_status()
        data = r.json()["daily"]
        i = 0 if now.hour < 12 else 1
        mj = float(data["shortwave_radiation_sum"][i])
        kwh = kwp * (mj / 3.6) * PERFORMANCE_RATIO
        return {"kwh": round(kwh, 2), "day": "today" if i == 0 else "tomorrow", "source": "open-meteo"}
    except Exception as exc:
        return {"kwh": None, "error": str(exc)[:120]}
