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
    "target_soc": 100,
    "min_spread": 0.03,
    "discharge_hours": 4.0,
    "peak_only_discharge": False,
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


def _runs(hz: list[dict], below: list[bool]) -> list[list[int]]:
    """Maximal runs of consecutive 15-min slots (same day) that are below their day average."""
    runs: list[list[int]] = []
    for i, ok in enumerate(below):
        if not ok:
            continue
        if runs and runs[-1][-1] == i - 1 and hz[i - 1]["dt"].date() == hz[i]["dt"].date() \
                and hz[i]["dt"] - hz[i - 1]["dt"] == timedelta(minutes=15):
            runs[-1].append(i)
        else:
            runs.append([i])
    return runs


def _best_sub(hz: list[dict], run: list[int], n: int) -> list[int]:
    best, score = run[:n], None
    for s in range(0, len(run) - n + 1):
        sub = run[s:s + n]
        v = sum(hz[j]["price"] for j in sub) / n
        if score is None or v < score:
            best, score = sub, v
    return best


def make_plan(prices: list[dict], soc: float | None, cfg: dict[str, Any],
              solar: dict[str, Any] | None = None, now: datetime | None = None) -> dict[str, Any]:
    tz = ZoneInfo(cfg.get("timezone", "Europe/Amsterdam"))
    now = (now or datetime.now(timezone.utc)).astimezone(tz)
    floor = now.replace(minute=(now.minute // 15) * 15, second=0, microsecond=0)
    allp = [{"dt": parse(s["start"]).astimezone(tz), "price": s["price"]} for s in prices]
    by_day: dict[Any, list[float]] = {}
    for h in allp:
        by_day.setdefault(h["dt"].date(), []).append(h["price"])
    day_avg = {d: sum(v) / len(v) for d, v in by_day.items()}
    hz = sorted((h for h in allp if floor <= h["dt"] < floor + timedelta(hours=24)), key=lambda h: h["dt"])
    plan: dict[str, Any] = {
        "created": now.isoformat(timespec="seconds"), "charge": [], "discharge": [],
        "target_soc": int(cfg["target_soc"]), "discharge_control": False, "verdict": "no_data",
        "headline": "", "why": [], "horizon_slots": len(hz), "soc": soc, "saving_eur": None,
        "solar": solar or {}, "need_kwh": 0.0,
        "day_avgs": {lbl: round(v, 4) for d, v in sorted(day_avg.items())
                     if (lbl := _day_label(datetime.combine(d, datetime.min.time(), tz), now)) in ("today", "tomorrow")},
    }
    if len(hz) < 16:
        plan["headline"] = "Not enough price data yet. Tomorrow's prices usually appear mid-afternoon."
        return plan

    pr = [h["price"] for h in hz]
    lo_all, hi_all = min(pr), max(pr)
    plan["stats"] = {"min": round(lo_all, 4), "max": round(hi_all, 4),
                     "avg": round(sum(pr) / len(pr), 4), "now": round(hz[0]["price"], 4)}
    below = [h["price"] < day_avg[h["dt"].date()] for h in hz]
    above = [h["price"] >= day_avg[h["dt"].date()] for h in hz]

    cap = cfg["capacity_kwh"]
    soc_now = 50.0 if soc is None else float(soc)
    target = float(cfg["target_soc"])
    gap_kwh = max(0.0, (target - soc_now) / 100 * cap)
    solar_batt = 0.0
    if solar and solar.get("kwh") is not None:
        solar_batt = min(cap, max(0.0, solar["kwh"] - cfg["daily_home_kwh"] * 0.4))
    need_kwh = max(0.0, gap_kwh - solar_batt)
    plan["need_kwh"] = round(need_kwh, 2)
    n = min(48, math.ceil(need_kwh / (cfg["charge_kw"] * 0.25))) if need_kwh > 0.5 else 0

    runs = _runs(hz, below)
    charge_idx: list[int] = []
    if n and runs:
        remaining, pool = n, [r for r in runs]
        for _ in range(2):
            if remaining <= 0 or not pool:
                break
            fit = [r for r in pool if len(r) >= remaining]
            if fit:
                cands = [(_best_sub(hz, r, remaining), r) for r in fit]
                pick, run = min(cands, key=lambda c: sum(hz[j]["price"] for j in c[0]) / len(c[0]))
            else:
                run = max(pool, key=len)
                pick = run
            charge_idx += pick
            remaining -= len(pick)
            pool = [r for r in pool if r is not run]
    charge_idx = sorted(charge_idx)

    exp_idx = [i for i, ok in enumerate(above) if ok]
    hi = sum(hz[j]["price"] for j in exp_idx) / len(exp_idx) if exp_idx else hi_all
    taken = set(charge_idx)
    peak_blocks: list[list[int]] = []
    m = max(4, int(cfg["discharge_hours"] * 4))
    for size in ([m // 2, m // 2] if m >= 8 else [m]):
        b = _best_block(hz, size, True, taken)
        if b:
            peak_blocks.append(b)
            taken |= set(range(max(0, b[0] - 4), min(len(hz), b[-1] + 5)))
    if peak_blocks:
        plan["discharge"] = sorted(_dedupe([_window(hz, b, now) for b in peak_blocks]), key=lambda w: (w["date"], w["start"]))
        plan["discharge_control"] = bool(cfg.get("peak_only_discharge"))
    lo = sum(hz[j]["price"] for j in charge_idx) / len(charge_idx) if charge_idx else None
    avg_today = day_avg[hz[0]["dt"].date()]
    spread = (hi * cfg["efficiency"] - lo) if lo is not None else None
    plan.update(avg_low=round(lo, 4) if lo is not None else None, avg_high=round(hi, 4),
                spread=round(spread, 4) if spread is not None else None)

    why = [f"Battery is at {soc_now:.0f}%, target {target:.0f}%: {gap_kwh:.1f} kWh to fill."]
    if solar and solar.get("kwh") is not None:
        if solar_batt >= 0.3:
            why.append(f"Solar forecast for {solar.get('day', 'the next day')}: about {solar['kwh']:.1f} kWh, "
                       f"roughly {solar_batt:.1f} kWh can reach the battery. Grid need: {need_kwh:.1f} kWh.")
        else:
            why.append(f"Solar forecast for {solar.get('day', 'the next day')}: only about {solar['kwh']:.1f} kWh, "
                       f"your home uses most of it, so the grid has to fill {need_kwh:.1f} kWh.")
    else:
        why.append("No solar forecast available, so the grid has to fill the whole gap.")
    avgs = ", ".join(f"{k} {_ct(v)}" for k, v in plan["day_avgs"].items())
    why.append(f"Day averages: {avgs}. Cheap means below the day's average, expensive means above it.")

    if n == 0:
        plan["verdict"] = "full"
        why.append("No grid charging needed: the battery is full enough or the sun will fill it.")
        plan["headline"] = "Battery is covered, nothing to charge from the grid."
    elif not charge_idx:
        plan["verdict"] = "skip"
        why.append("No cheap hours found below the day's average in the next 24 hours.")
        plan["headline"] = "No cheap hours to charge in."
    elif spread is not None and spread < cfg["min_spread"]:
        plan["verdict"] = "skip"
        why.append(f"Cheap hours cost {_ct(lo)} but expensive hours average {_ct(hi)}. After losses the gain is only "
                   f"{_ct(max(spread, 0))} per kWh, below your {_ct(cfg['min_spread'])} minimum.")
        plan["headline"] = f"Not worth charging from the grid now: gain only {_ct(max(spread, 0))} per kWh."
        charge_idx = []
    else:
        plan["verdict"] = "worth"
        plan["charge"] = _dedupe([_window(hz, [j for j in charge_idx if hz[j]["dt"].date() == d], now)
                                  for d in sorted({hz[j]["dt"].date() for j in charge_idx})])
        c = plan["charge"][0]
        below_by = day_avg[hz[charge_idx[0]]["dt"].date()] - lo
        why.append(f"Charging block {c['start']}-{c['end']} ({c['day']}) costs {_ct(lo)}, {_ct(below_by)} below that day's average.")
        why.append(f"After {cfg['efficiency'] * 100:.0f}% round-trip losses each stored kWh saves about {_ct(spread)} "
                   f"against the expensive hours ({_ct(hi)} average).")
        plan["saving_eur"] = round(need_kwh * spread, 2)
        plan["headline"] = (f"Charge to {target:.0f}% at {c['start']}-{c['end']} ({c['day']}) for {_ct(lo)}, "
                            f"below the day average. Saves about \u20ac{plan['saving_eur']:.2f}.")

    if plan["discharge"]:
        ws = " and ".join(f"{w['start']}-{w['end']} ({w['day']})" for w in plan["discharge"])
        if plan["discharge_control"]:
            why.append(f"Battery only discharges in the most expensive hours: {ws}.")
        else:
            why.append(f"Most expensive hours: {ws}. The battery keeps powering your home the whole time, "
                       f"so you never buy power from the grid while it has charge.")
    why.append("Selling battery power back to the grid can't be set through the AlphaESS OpenAPI, "
               "it only controls charge and discharge windows.")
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
