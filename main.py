from __future__ import annotations

import base64
import hmac
import os
import secrets
from typing import Any
from urllib.parse import urlencode

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

from alphaess_cloud import AlphaESSApiError, AlphaESSUnavailable, make_driver
from config_store import load_config, save_config
from templates import DASHBOARD, SETUP

app = FastAPI(title="AlphaESS Google Home Bridge", version="1.1.0")
AUTH_SECRET = os.getenv("AUTH_SECRET", "")
TIMEZONE = os.getenv("TIMEZONE", "Europe/Amsterdam")
_oauth_codes: dict[str, str] = {}


def _secret() -> str:
    if len(AUTH_SECRET) < 24:
        raise HTTPException(503, "Set AUTH_SECRET to a random value of at least 24 characters.")
    return AUTH_SECRET


def _config() -> dict[str, Any]:
    values = {}
    for key in ("ALPHAESS_APP_ID", "ALPHAESS_APP_SECRET", "ALPHAESS_SYS_SN"):
        if os.getenv(key):
            values[key] = os.environ[key]
    try:
        values = {**load_config(_secret()), **values}
    except ValueError as exc:
        raise HTTPException(500, str(exc)) from exc
    values["TIMEZONE"] = os.getenv("TIMEZONE", values.get("TIMEZONE", TIMEZONE))
    return values


def _authorized(key: str | None) -> bool:
    return bool(key and AUTH_SECRET and hmac.compare_digest(key, AUTH_SECRET))


def _google_error(request_id: str, code: str, message: str) -> dict:
    return {"requestId": request_id, "payload": {"errorCode": code, "debugString": message}}


def _driver():
    return make_driver(_config())


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
async def home():
    return RedirectResponse("/setup", status_code=307)


@app.get("/setup", response_class=HTMLResponse)
async def setup_page(request: Request):
    auth = request.headers.get("authorization", "")
    expected = "Basic " + base64.b64encode(("setup:" + _secret()).encode()).decode()
    if not hmac.compare_digest(auth, expected):
        return HTMLResponse("Authentication required", status_code=401,
                            headers={"WWW-Authenticate": 'Basic realm="AlphaESS setup"'})
    return HTMLResponse(SETUP)


@app.post("/setup")
async def save_setup(
    request: Request,
    ALPHAESS_APP_ID: str = Form(...),
    ALPHAESS_APP_SECRET: str = Form(...),
    ALPHAESS_SYS_SN: str = Form(...),
    TIMEZONE: str = Form("Europe/Amsterdam"),
):
    auth = request.headers.get("authorization", "")
    expected = "Basic " + base64.b64encode(("setup:" + _secret()).encode()).decode()
    if not hmac.compare_digest(auth, expected):
        raise HTTPException(401, "Authentication required")
    values = {
        "ALPHAESS_APP_ID": ALPHAESS_APP_ID.strip(),
        "ALPHAESS_APP_SECRET": ALPHAESS_APP_SECRET.strip(),
        "ALPHAESS_SYS_SN": ALPHAESS_SYS_SN.strip(),
        "TIMEZONE": TIMEZONE.strip() or "Europe/Amsterdam",
    }
    save_config(_secret(), values)
    return RedirectResponse("/dashboard?key=" + AUTH_SECRET, status_code=303)


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(key: str | None = None):
    if not _authorized(key):
        raise HTTPException(401, "Open /dashboard?key=YOUR_AUTH_SECRET")
    return HTMLResponse(DASHBOARD)


@app.get("/api/live")
async def live(key: str | None = None):
    if not _authorized(key):
        raise HTTPException(401, "Unauthorized")
    try:
        data = await _driver().get_live_data()
        return data
    except (AlphaESSUnavailable, AlphaESSApiError) as exc:
        raise HTTPException(502, str(exc)) from exc


@app.post("/api/control")
async def control(request: Request, key: str | None = None):
    if not _authorized(key):
        raise HTTPException(401, "Unauthorized")
    try:
        body = await request.json()
        action = body.get("action")
        driver = _driver()
        if action == "charge":
            result = await driver.charge_now()
        elif action == "stop_charge":
            result = await driver.stop_charging()
        elif action == "hold_discharge":
            result = await driver.set_discharge_enabled(False)
        elif action == "resume_discharge":
            result = await driver.set_discharge_enabled(True)
        else:
            raise HTTPException(400, "Unknown control action.")
        return {"status": "SUCCESS", "action": action, **result}
    except HTTPException:
        raise
    except (AlphaESSUnavailable, AlphaESSApiError) as exc:
        raise HTTPException(502, str(exc)) from exc


@app.get("/auth")
async def auth(redirect_uri: str, state: str):
    if not redirect_uri.startswith("https://"):
        raise HTTPException(400, "redirect_uri must use HTTPS")
    code = secrets.token_urlsafe(32)
    _oauth_codes[code] = "alphaess-user-1"
    return RedirectResponse(redirect_uri + "?" + urlencode({"code": code, "state": state}), status_code=302)


class TokenRequest(BaseModel):
    grant_type: str
    code: str | None = None
    refresh_token: str | None = None


@app.post("/token")
async def token(body: TokenRequest):
    if body.grant_type == "authorization_code" and body.code and _oauth_codes.pop(body.code, None):
        return {"token_type": "Bearer", "access_token": AUTH_SECRET, "refresh_token": AUTH_SECRET, "expires_in": 31536000}
    if body.grant_type == "refresh_token" and body.refresh_token and _authorized(body.refresh_token):
        return {"token_type": "Bearer", "access_token": AUTH_SECRET, "refresh_token": AUTH_SECRET, "expires_in": 31536000}
    raise HTTPException(400, "invalid_grant")


def _devices() -> list[dict]:
    return [
        {
            "id": "alphaess-battery", "type": "action.devices.types.BATTERY",
            "traits": ["action.devices.traits.EnergyStorage"],
            "name": {"name": "AlphaESS Battery"},
            "willReportState": False,
            "attributes": {"queryOnlyEnergyStorage": True, "energyStorageDistanceUnitForGoogle": "PERCENTAGE", "isRechargeable": True},
            "deviceInfo": {"manufacturer": "AlphaESS", "model": "Energy Storage System", "hwVersion": "unknown", "swVersion": "1.1.0"},
        },
        {
            "id": "alphaess-grid-charge", "type": "action.devices.types.SWITCH",
            "traits": ["action.devices.traits.OnOff"], "name": {"name": "AlphaESS Grid Charging"},
            "willReportState": False, "attributes": {},
        },
        {
            "id": "alphaess-discharge", "type": "action.devices.types.SWITCH",
            "traits": ["action.devices.traits.OnOff"], "name": {"name": "AlphaESS Battery Discharge"},
            "willReportState": False, "attributes": {},
        },
    ]


@app.post("/smarthome")
async def smarthome(request: Request):
    body = await request.json()
    supplied = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not _authorized(supplied):
        raise HTTPException(401, "Invalid bearer token")
    request_id = body.get("requestId", "unknown")
    inputs = body.get("inputs", [])
    if not inputs:
        return JSONResponse(_google_error(request_id, "INVALID_ARGUMENT", "Missing inputs"))
    intent = inputs[0].get("intent")
    payload = inputs[0].get("payload", {})

    if intent == "action.devices.SYNC":
        return {"requestId": request_id, "payload": {"agentUserId": "alphaess-user-1", "devices": _devices()}}

    if intent == "action.devices.QUERY":
        try:
            ids = payload.get("devices", [])
            driver = _driver()
            result = {}
            needs_charge = any(x.get("id") == "alphaess-grid-charge" for x in ids)
            needs_discharge = any(x.get("id") == "alphaess-discharge" for x in ids)
            charge = await driver.get_charge_config() if needs_charge else {}
            discharge = await driver.get_discharge_config() if needs_discharge else {}
            for device in ids:
                did = device.get("id")
                if did == "alphaess-battery":
                    live_data = await driver.get_live_data()
                    result[did] = {
                        "status": "SUCCESS",
                        "capacityRemaining": {"rawValue": float(live_data["soc"] or 0), "unit": "PERCENTAGE"},
                        "isCharging": float(live_data["pbat"] or 0) < 0,
                    }
                elif did == "alphaess-grid-charge":
                    result[did] = {"status": "SUCCESS", "on": bool(int(charge.get("gridCharge", 0)))}
                elif did == "alphaess-discharge":
                    result[did] = {"status": "SUCCESS", "on": bool(int(discharge.get("ctrDis", 0)))}
                else:
                    result[did] = {"status": "ERROR", "errorCode": "deviceNotFound"}
            return {"requestId": request_id, "payload": {"devices": result}}
        except (AlphaESSUnavailable, AlphaESSApiError) as exc:
            return JSONResponse(_google_error(request_id, "deviceOffline", str(exc)))

    if intent == "action.devices.EXECUTE":
        commands = []
        driver = _driver()
        for command in payload.get("commands", []):
            for execution in command.get("execution", []):
                params = execution.get("params", {})
                on = bool(params.get("on"))
                for device in command.get("devices", []):
                    did = device.get("id")
                    try:
                        if did == "alphaess-grid-charge":
                            result = await (driver.charge_now() if on else driver.stop_charging())
                        elif did == "alphaess-discharge":
                            result = await driver.set_discharge_enabled(on)
                        else:
                            commands.append({"ids": [did], "status": "ERROR", "errorCode": "deviceNotFound"})
                            continue
                        commands.append({"ids": [did], "status": "SUCCESS", "states": {"on": on, "online": True}})
                    except (AlphaESSUnavailable, AlphaESSApiError) as exc:
                        commands.append({"ids": [did], "status": "ERROR", "errorCode": "hardError", "debugString": str(exc)})
        return {"requestId": request_id, "payload": {"commands": commands}}

    return JSONResponse(_google_error(request_id, "notSupported", f"Unsupported intent: {intent}"))
