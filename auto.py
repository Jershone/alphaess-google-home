"""Price + solar aware battery planner (v2) and background scheduler."""
from __future__ import annotations

import asyncio
import math
import time
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from pricing import fetch_slots, parse
from solar import solar_kwh

DEFAULTS: dict[str, Any] = {
    "enabled": False,
    "markup": 0.0179,
    "capacity_kwh": 10.0,
    "charge_kw": 3.0,
    "efficiency": 0.85,
    "target_soc": 90,
    "min_spread": 0.04,
    "discharge_hours": 4.0,
    "peak_only_discharge": True,
    "plan_time": "15:30",
    "min_write_hours": 20,
    "pv_kwp": 5.0,
    "daily_home_kwh": 10.0,
    "lat": 52.37,
    "lon": 5.22,
}


def _hhmm(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def _ct(v: float) -> str:
    return f"{v * 100:.1f} ct"


def _day_label(dt: datetime, now: datetime) -> str:
    d = (dt.date() - now.date()).days
    return "today" if d == 0 else "tomorrow" if d == 1 else dt.strftime("%a %d %b")


def _best_block(hz: list[dict], n: int, want_max: bool, taken: set[int]) -> list[int] | None:
    """Best run of n consecutive 15-min slots on one calendar day, avoiding taken indices."""
    best, best_score = None, None
    for i in range(0, len(hz) - n + 1):
        idx = range(i, i + n)
        if any(j in taken for j in idx):
            continue
        if hz[i]["dt"].date() != hz[i + n - 1]["dt"].date():
            continue
        if hz[i + n - 1]["dt"] - hz[i]["dt"] != timedelta(minutes=15 * (n - 1)):
            continue
        score = sum(hz[j]["price"] for j in idx) / n
        if best_score is None or (score > best_score if want_max else score < best_score):
            best, best_score = list(idx), score
    return best


def _window(hz: list[dict], idx: list[int], now: datetime) -> dict[str, Any]:
    first, last = hz[idx[0]]["dt"], hz[idx[-1]]["dt"] + timedelta(minutes=15)
    end = "23:59" if last.date() != first.date() else _hhmm(last)
    return {"start": _hhmm(first), "end": end, "date": first.date().isoformat(),
            "day": _day_label(first, now), "slots": len(idx),
            "hours": round(len(idx) / 4, 2),
            "avg": round(sum(hz[j]["price"] for j in idx) / len(idx), 4)}


def _dedupe(ws: list[dict]) -> list[dict]:
    """Schedules repeat daily, so two windows may not overlap in time of day."""
    out: list[dict] = []
    for w in sorted(ws, key=lambda w: w["start"]):
        if out and w["start"] < out[-1]["end"]:
            continue
        out.append(w)
    return out[:2]


def make_plan(prices: list[dict], soc: float | None, cfg: dict[str, Any],
              solar: dict[str, Any] | None = None, now: datetime | None = None) -> dict[str, Any]:
    tz = ZoneInfo(cfg.get("timezone", "Europe/Amsterdam"))
    now = (now or datetime.now(timezone.utc)).astimezone(tz)
    floor = now.replace(minute=(now.minute // 15) * 15, second=0, microsecond=0)
    hz = [{"dt": parse(s["start"]).astimezone(tz), "price": s["price"]} for s in prices]
    hz = [h for h in hz if floor <= h["dt"] < floor + timedelta(hours=24)]
    hz.sort(key=lambda h: h["dt"])
    plan: dict[str, Any] = {
        "created": now.isoformat(timespec="seconds"), "charge": [], "discharge": [],
        "target_soc": int(cfg["target_soc"]), "discharge_control": False, "verdict": "no_data",
        "headline": "", "why": [], "horizon_slots": len(hz), "soc": soc, "saving_eur": None,
        "solar": solar or {}, "need_kwh": 0.0,
    }
    if len(hz) < 16:
        plan["headline"] = "Not enough price data yet. Tomorrow's prices usually appear mid-afternoon."
        return plan

    prices_only = [h["price"] for h in hz]
    avg_all, lo_all, hi_all = sum(prices_only) / len(hz), min(prices_only), max(prices_only)
    plan["stats"] = {"min": round(lo_all, 4), "max": round(hi_all, 4), "avg": round(avg_all, 4),
                     "now": round(hz[0]["price"], 4)}

    cap = cfg["capacity_kwh"]
    soc_now = 50.0 if soc is None else float(soc)
    gap_kwh = max(0.0, (cfg["target_soc"] - soc_now) / 100 * cap)
    solar_batt = 0.0
    if solar and solar.get("kwh") is not None:
        day_load = cfg["daily_home_kwh"] * 0.4
        solar_batt = min(cap, max(0.0, solar["kwh"] - day_load))
    need_kwh = max(0.0, gap_kwh - solar_batt)
    plan["need_kwh"] = round(need_kwh, 2)

    per_slot = cfg["charge_kw"] * 0.25
    n_charge = min(48, math.ceil(need_kwh / per_slot)) if need_kwh > 0.2 else 0
    m = max(4, int(cfg["discharge_hours"] * 4))

    charge_idx: list[int] = []
    if n_charge:
        block = _best_block(hz, n_charge, False, set())
        if block is None:
            cheap = sorted(range(len(hz)), key=lambda j: hz[j]["price"])[:n_charge]
            charge_idx = sorted(cheap)
        else:
            charge_idx = block
    taken = set(charge_idx)
    peak_blocks: list[list[int]] = []
    if m >= 8:
        half = m // 2
        for _ in range(2):
            b = _best_block(hz, half, True, taken)
            if b:
                peak_blocks.append(b)
                taken |= set(range(max(0, b[0] - 4), min(len(hz), b[-1] + 5)))
    else:
        b = _best_block(hz, m, True, taken)
        if b:
            peak_blocks.append(b)
    peak_idx = sorted(j for b in peak_blocks for j in b)

    if charge_idx:
        lo = sum(hz[j]["price"] for j in charge_idx) / len(charge_idx)
        lo_label = "grid charging"
    else:
        quart = sorted(prices_only)[: max(4, len(hz) // 4)]
        lo = sum(quart) / len(quart)
        lo_label = "the cheapest quarter of hours"
    hi = sum(hz[j]["price"] for j in peak_idx) / len(peak_idx) if peak_idx else avg_all
    spread = hi * cfg["efficiency"] - lo
    plan.update(avg_low=round(lo, 4), avg_high=round(hi, 4), spread=round(spread, 4))
    worth = spread >= cfg["min_spread"]
    plan["verdict"] = "worth" if worth else "skip"

    why: list[str] = []
    why.append(f"Battery is at {soc_now:.0f}% and the target is {cfg['target_soc']}%, so it is {gap_kwh:.1f} kWh short.")
    if solar and solar.get("kwh") is not None:
        if solar_batt >= 0.3:
            why.append(f"Solar forecast for {solar.get('day', 'the next day')}: about {solar['kwh']:.1f} kWh, "
                       f"roughly {solar_batt:.1f} kWh of it can reach the battery. Grid need: {need_kwh:.1f} kWh.")
        else:
            why.append(f"Solar forecast for {solar.get('day', 'the next day')}: only about {solar['kwh']:.1f} kWh, "
                       f"and your home uses most of it, so the grid has to fill {need_kwh:.1f} kWh.")
    else:
        why.append("No solar forecast available, so the plan assumes the grid has to fill the whole gap.")
    why.append(f"Prices in the next 24 h range from {_ct(lo_all)} to {_ct(hi_all)}, average {_ct(avg_all)}.")

    if worth:
        if charge_idx:
            plan["charge"] = _dedupe([_window(hz, [j for j in charge_idx if hz[j]["dt"].date() == d], now)
                                      for d in sorted({hz[j]["dt"].date() for j in charge_idx})])
            c = plan["charge"][0]
            why.append(f"Cheapest {n_charge / 4:.2g} h block is {c['start']}-{c['end']} ({c['day']}) at {_ct(lo)} per kWh.")
        else:
            why.append("No grid charging needed, the battery is already full enough or the sun will fill it.")
        if cfg.get("peak_only_discharge") and peak_blocks:
            plan["discharge"] = _dedupe([_window(hz, b, now) for b in peak_blocks])
            plan["discharge_control"] = True
            ws = " and ".join(f"{w['start']}-{w['end']} ({w['day']})" for w in plan["discharge"])
            why.append(f"Most expensive hours: {ws}, avg {_ct(hi)}. The battery covers the home then, outside them it rests.")
        why.append(f"After {cfg['efficiency'] * 100:.0f}% round-trip losses each kWh cycled earns about {_ct(spread)}.")
        if charge_idx:
            plan["saving_eur"] = round(need_kwh * spread, 2)
        w = plan["charge"][0] if plan["charge"] else None
        parts = []
        if w:
            parts.append(f"Charge {w['start']}-{w['end']} ({w['day']}) at {_ct(lo)}")
        if plan["discharge"]:
            parts.append("power the home " + " and ".join(f"{d['start']}-{d['end']}" for d in plan["discharge"]) + f" at {_ct(hi)}")
        plan["headline"] = ", ".join(parts).capitalize() + "." if parts else "Battery is fine as it is."
        if plan["saving_eur"]:
            plan["headline"] += f" Saves about \u20ac{plan['saving_eur']:.2f}."
    else:
        why.append(f"Best case gain is only {_ct(max(spread, 0))} per kWh against {lo_label}, below your {_ct(cfg['min_spread'])} minimum.")
        why.append("The battery keeps powering the home as normal and nothing is scheduled.")
        plan["headline"] = f"Not worth cycling the battery now: the price gap is only {_ct(max(spread, 0))} after losses."
    plan["why"] = why
    return plan


class AutoState:
    def __init__(self) -> None:
        self.last_plan: dict[str, Any] | None = None
        self.last_applied_at = 0.0
        self.last_applied_key = ""
        self.last_run_day = ""
        self.last_error = ""
        self.applied = False
        self.ai: dict[str, Any] = {"key": "", "text": "", "error": ""}


STATE = AutoState()


def plan_key(plan: dict[str, Any]) -> str:
    return repr((plan["charge"], plan["discharge"], plan["discharge_control"], plan["target_soc"]))


async def run_once(driver, cfg: dict[str, Any], apply: bool, force: bool = False) -> dict[str, Any]:
    tzn = cfg.get("timezone", "Europe/Amsterdam")
    prices = await fetch_slots(tzn, cfg["markup"])
    try:
        live = await driver.get_live_data()
        soc = float(live.get("soc") or 0)
    except Exception:
        soc = None
    now = datetime.now(ZoneInfo(tzn))
    solar = await solar_kwh(cfg["lat"], cfg["lon"], cfg["pv_kwp"], tzn, now)
    plan = make_plan(prices, soc, cfg, solar)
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
                if _hhmm(now) >= cfg["plan_time"] and STATE.last_run_day != day:
                    plan = await run_once(get_driver(), cfg, apply=True)
                    if plan["horizon_slots"] >= 80 or _hhmm(now) >= "22:00":
                        STATE.last_run_day = day
                    STATE.last_error = ""
        except Exception as exc:
            STATE.last_error = str(exc)
        await asyncio.sleep(120)
