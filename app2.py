"""Entry point: original bridge + dynamic-price auto mode. Run with `uvicorn app2:app`."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse

import ai
import auto
from alphaess_cloud import AlphaESSApiError, AlphaESSUnavailable
from config_store import load_config, save_config
from dashboard_ui import DASHBOARD
from main import AUTH_SECRET, _authorized, _config, _driver, _secret, app
from pricing import fetch_slots

app.version = "2.1.0"
app.router.routes = [r for r in app.router.routes if getattr(r, "path", None) != "/dashboard"]

NUMERIC = {"markup": float, "capacity_kwh": float, "charge_kw": float, "efficiency": float,
           "target_soc": int, "min_spread": float, "discharge_hours": float, "min_write_hours": float,
           "pv_kwp": float, "daily_home_kwh": float, "lat": float, "lon": float}


def auto_cfg() -> dict[str, Any]:
    stored = _config().get("AUTO", {})
    cfg = {**auto.DEFAULTS, **stored}
    cfg["timezone"] = _config().get("TIMEZONE", "Europe/Amsterdam")
    return cfg


def _check(key: str | None) -> None:
    if not _authorized(key):
        raise HTTPException(401, "Unauthorized")


async def _apply(driver, plan):
    """Write plan through the existing driver plumbing (documented schedule endpoints only)."""
    def pair(ws, i):
        return (ws[i]["start"], ws[i]["end"]) if i < len(ws) else ("00:00", "00:00")
    charge, dis = plan["charge"], plan["discharge"]
    c1, c2, d1, d2 = pair(charge, 0), pair(charge, 1), pair(dis, 0), pair(dis, 1)

    async def op(client, rec):
        await client.updateChargeConfigInfo(
            sysSn=driver.sys_sn, batHighCap=int(plan["target_soc"]), gridCharge=1 if charge else 0,
            timeChaf1=c1[0], timeChae1=c1[1], timeChaf2=c2[0], timeChae2=c2[1])
        await driver._write_result(client, rec)
        cur = await client.getDisChargeConfigInfo(driver.sys_sn)
        if not isinstance(cur, dict) or "batUseCap" not in cur:
            raise AlphaESSApiError("Charge schedule written, but current discharge settings are unreadable; discharge left untouched.")
        await client.updateDisChargeConfigInfo(
            sysSn=driver.sys_sn, batUseCap=cur["batUseCap"], ctrDis=1 if plan["discharge_control"] else 0,
            timeDisf1=d1[0], timeDise1=d1[1], timeDisf2=d2[0], timeDise2=d2[1])
        await driver._write_result(client, rec)
        return {"ok": True}
    return await driver._run(op)


class _Driver:
    """Adapter so auto.run_once can call driver.apply_schedule."""
    def __init__(self, d): self.d = d
    async def get_live_data(self): return await self.d.get_live_data()
    async def apply_schedule(self, plan): return await _apply(self.d, plan)


def _auto_driver() -> _Driver:
    return _Driver(_driver())


@asynccontextmanager
async def lifespan(_app):
    task = asyncio.create_task(auto.loop(auto_cfg, _auto_driver))
    yield
    task.cancel()

app.router.lifespan_context = lifespan


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(key: str | None = None):
    _check(key)
    return HTMLResponse(DASHBOARD)


@app.get("/api/prices")
async def prices(key: str | None = None):
    _check(key)
    cfg = auto_cfg()
    slots = await fetch_slots(cfg["timezone"], cfg["markup"])
    if not slots:
        raise HTTPException(502, "Price feed unavailable.")
    return {"slots": slots, "markup": cfg["markup"]}


@app.get("/api/auto")
async def auto_get(key: str | None = None):
    _check(key)
    s = auto.STATE
    return {"config": auto_cfg(), "plan": s.last_plan, "applied_now": s.applied,
            "last_applied_at": s.last_applied_at, "error": s.last_error}


@app.post("/api/auto")
async def auto_set(request: Request, key: str | None = None):
    _check(key)
    body = await request.json()
    new = {**_config().get("AUTO", {})}
    for k, v in body.items():
        if k in NUMERIC:
            try:
                new[k] = NUMERIC[k](v)
            except (TypeError, ValueError):
                raise HTTPException(400, f"Invalid value for {k}")
        elif k in ("enabled", "peak_only_discharge"):
            new[k] = bool(v)
        elif k == "plan_time" and isinstance(v, str) and len(v) == 5:
            new[k] = v
    if not 0 < new.get("efficiency", 0.85) <= 1 or not 10 <= new.get("target_soc", 90) <= 100:
        raise HTTPException(400, "efficiency must be 0-1 and target_soc 10-100")
    stored = load_config(_secret())
    stored["AUTO"] = new
    save_config(_secret(), stored)
    auto.STATE.last_run_day = ""
    return {"status": "SUCCESS", "config": auto_cfg()}


@app.post("/api/auto/plan")
async def auto_plan(request: Request, key: str | None = None):
    _check(key)
    body = await request.json() if request.headers.get("content-length", "0") != "0" else {}
    try:
        plan = await auto.run_once(_auto_driver(), auto_cfg(), apply=bool(body.get("apply")), force=bool(body.get("apply")))
    except (AlphaESSUnavailable, AlphaESSApiError) as exc:
        raise HTTPException(502, str(exc)) from exc
    return plan


@app.post("/api/auto/explain")
async def auto_explain(key: str | None = None):
    _check(key)
    plan = auto.STATE.last_plan
    if not plan or plan.get("verdict") == "no_data":
        raise HTTPException(409, "Make a plan first.")
    cache = auto.STATE.ai
    k = auto.plan_key(plan) + str(plan.get("soc")) + plan.get("headline", "")
    if cache["key"] == k and cache["text"]:
        return {"text": cache["text"], "cached": True, "model": ai.MODEL}
    try:
        text = await ai.explain(plan)
    except Exception as exc:
        cache["error"] = str(exc)
        raise HTTPException(502, str(exc)) from exc
    cache.update(key=k, text=text, error="")
    return {"text": text, "cached": False, "model": ai.MODEL}
