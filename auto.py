"""Price-driven battery planner + background scheduler."""
from __future__ import annotations

import asyncio
import math
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from pricing import fetch_slots, parse

DEFAULTS: dict[str, Any] = {
    "enabled": False,
    "markup": 0.0179,
    "capacity_kwh": 10.0,
    "charge_kw": 3.0,
    "efficiency": 0.85,
    "target_soc": 90,
    "min_spread": 0.03,
    "discharge_hours": 4.0,
    "peak_only_discharge": True,
    "plan_time": "15:30",
    "min_write_hours": 20,
}


def _hhmm(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def _windows(slots: list[dict], tz: ZoneInfo, max_windows: int = 2) -> list[dict]:
    """Merge chosen 15-min slots into <=max_windows same-day windows on the 15-min grid."""
    if not slots:
        return []
    items = sorted(((parse(s["start"]).astimezone(tz), s["price"]) for s in slots), key=lambda x: x[0])
    runs: list[list] = []
    for start, price in items:
        if runs and runs[-1][-1][0] + timedelta(minutes=15) == start and runs[-1][-1][0].date() == start.date():
            runs[-1].append((start, price))
        else:
            runs.append([(start, price)])
    runs.sort(key=lambda r: len(r), reverse=True)
    keep = sorted(runs[:max_windows], key=lambda r: r[0][0])
    out = []
    for r in keep:
        end = r[-1][0] + timedelta(minutes=15)
        end_s = "23:59" if end.date() != r[0][0].date() else _hhmm(end)
        out.append({"start": _hhmm(r[0][0]), "end": end_s, "slots": len(r),
                    "avg": round(sum(p for _, p in r) / len(r), 4)})
    out.sort(key=lambda w: w["start"])
    clean: list[dict] = []
    for w in out:
        if clean and w["start"] < clean[-1]["end"]:
            continue
        clean.append(w)
    return clean


def make_plan(prices: list[dict], soc: float | None, cfg: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    tz = ZoneInfo(cfg.get("timezone", "Europe/Amsterdam"))
    now = (now or datetime.now(timezone.utc)).astimezone(tz)
    floor = now.replace(minute=(now.minute // 15) * 15, second=0, microsecond=0)
    horizon = [s for s in prices if floor <= parse(s["start"]).astimezone(tz) < floor + timedelta(hours=24)]
    plan: dict[str, Any] = {"created": now.isoformat(timespec="seconds"), "charge": [], "discharge": [],
                            "target_soc": int(cfg["target_soc"]), "discharge_control": False,
                            "reason": "", "horizon_slots": len(horizon)}
    if len(horizon) < 16:
        plan["reason"] = "Not enough price data yet."
        return plan

    soc_now = 50.0 if soc is None else float(soc)
    need_kwh = max(0.0, (cfg["target_soc"] - soc_now) / 100 * cfg["capacity_kwh"])
    per_slot = cfg["charge_kw"] * 0.25
    n_charge = min(len(horizon) // 2, math.ceil(need_kwh / per_slot)) if need_kwh > 0 else 0
    n_dis = min(len(horizon) // 2, int(cfg["discharge_hours"] * 4))

    by_price = sorted(horizon, key=lambda s: s["price"])
    cheap = by_price[:n_charge]
    peak = by_price[::-1][:n_dis]
    if not cheap or not peak:
        plan["reason"] = "Battery already near target, nothing to charge."
    else:
        avg_lo = sum(s["price"] for s in cheap) / len(cheap)
        avg_hi = sum(s["price"] for s in peak) / len(peak)
        spread = avg_hi * cfg["efficiency"] - avg_lo
        plan["avg_low"], plan["avg_high"], plan["spread"] = round(avg_lo, 4), round(avg_hi, 4), round(spread, 4)
        if spread >= cfg["min_spread"]:
            plan["charge"] = _windows(cheap, tz)
            plan["reason"] = f"Charging at avg {avg_lo*100:.1f} ct, peak avg {avg_hi*100:.1f} ct (net spread {spread*100:.1f} ct)."
        else:
            plan["reason"] = f"Spread {spread*100:.1f} ct is below the {cfg['min_spread']*100:.1f} ct minimum, so no grid charging."
    if cfg.get("peak_only_discharge") and peak:
        plan["discharge"] = _windows(peak, tz)
        plan["discharge_control"] = bool(plan["discharge"])
    return plan


class AutoState:
    def __init__(self) -> None:
        self.last_plan: dict[str, Any] | None = None
        self.last_applied_at: float = 0.0
        self.last_applied_key: str = ""
        self.last_run_day: str = ""
        self.last_error: str = ""
        self.applied: bool = False


STATE = AutoState()


def plan_key(plan: dict[str, Any]) -> str:
    return repr((plan["charge"], plan["discharge"], plan["discharge_control"], plan["target_soc"]))


async def run_once(driver, cfg: dict[str, Any], apply: bool, force: bool = False) -> dict[str, Any]:
    prices = await fetch_slots(cfg.get("timezone", "Europe/Amsterdam"), cfg["markup"])
    try:
        live = await driver.get_live_data()
        soc = float(live.get("soc") or 0)
    except Exception:
        soc = None
    plan = make_plan(prices, soc, cfg)
    STATE.last_plan = plan
    STATE.applied = False
    if apply and plan["horizon_slots"] >= 16:
        key = plan_key(plan)
        too_soon = time.time() - STATE.last_applied_at < cfg["min_write_hours"] * 3600
        if key == STATE.last_applied_key and not force:
            plan["note"] = "Schedule unchanged, nothing written."
        elif too_soon and not force:
            plan["note"] = "Write limit guard: AlphaESS documents one schedule write per day."
        else:
            await driver.apply_schedule(plan)
            STATE.last_applied_at, STATE.last_applied_key, STATE.applied = time.time(), key, True
            plan["note"] = "Schedule written to AlphaESS."
    return plan


async def loop(get_cfg, get_driver) -> None:
    while True:
        try:
            cfg = get_cfg()
            if cfg["enabled"]:
                tz = ZoneInfo(cfg.get("timezone", "Europe/Amsterdam"))
                now = datetime.now(tz)
                day = now.date().isoformat()
                due = _hhmm(now) >= cfg["plan_time"] and STATE.last_run_day != day
                if due:
                    plan = await run_once(get_driver(), cfg, apply=True)
                    if plan["horizon_slots"] >= 80 or _hhmm(now) >= "22:00":
                        STATE.last_run_day = day
                    STATE.last_error = ""
        except Exception as exc:
            STATE.last_error = str(exc)
        await asyncio.sleep(120)
