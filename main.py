from __future__ import annotations

import hmac
import os
import secrets
from typing import Any
from urllib.parse import urlencode

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

from alphaess_cloud import AlphaESSUnavailable, make_driver
from config_store import load_config, save_config
from templates import DASHBOARD, SETUP

app = FastAPI(title="AlphaESS Google Home Bridge", version="1.0.0")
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


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
async def home():
    return RedirectResponse("/setup", status_code=307)


@app.get("/setup", response_class=HTMLResponse)
async def setup_page(request: Request):
    auth = request.headers.get("authorization", "")
    expected = "Basic " + __import__("base64").b64encode(("setup:" + _secret()).encode()).decode()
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
    expected = "Basic " + __import__("base64").b64encode(("setup:" + _secret()).encode()).decode()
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
        data = await make_driver(_config()).get_live_data()
        return {k: data.get(k) for k in ("soc", "pbat", "ppv", "pgrid", "pload")}
    except AlphaESSUnavailable as exc:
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
            "deviceInfo": {"manufacturer": "AlphaESS", "model": "Energy Storage System", "hwVersion": "unknown", "swVersion": "1.0.0"},
        },
        {
            "id": "alphaess-charge-now", "type": "action.devices.types.SWITCH",
            "traits": ["action.devices.traits.OnOff"], "name": {"name": "Charge Battery Now"},
            "willReportState": False, "attributes": {},
        },
        {
            "id": "alphaess-hold-battery", "type": "action.devices.types.SWITCH",
            "traits": ["action.devices.traits.OnOff"], "name": {"name": "Hold Battery Discharge"},
            "willReportState": False, "attributes": {},
        },
    ]


@app.post("/smarthome")
async def smarthome(request: Request):
    body = await request.json()
    headers = request.headers.get("authorization", "")
    supplied = headers.removeprefix("Bearer ").strip()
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
        ids = payload.get("devices", [])
        try:
            data = await make_driver(_config()).get_live_data()
        except AlphaESSUnavailable as exc:
            return JSONResponse(_google_error(request_id, "deviceOffline", str(exc)))
        result = {}
        for device in ids:
            did = device.get("id")
            if did == "alphaess-battery":
                result[did] = {
                    "status": "SUCCESS",
                    "capacityRemaining": {"rawValue": float(data["soc"] or 0), "unit": "PERCENTAGE"},
                    "isCharging": float(data["pbat"] or 0) < 0,
                }
            elif did in ("alphaess-charge-now", "alphaess-hold-battery"):
                result[did] = {"status": "ERROR", "errorCode": "functionNotSupported"}
            else:
                result[did] = {"status": "ERROR", "errorCode": "deviceNotFound"}
        return {"requestId": request_id, "payload": {"devices": result}}

    if intent == "action.devices.EXECUTE":
        commands = []
        for command in payload.get("commands", []):
            for execution in command.get("execution", []):
                for device in command.get("devices", []):
                    commands.append({"ids": [device.get("id")], "status": "ERROR", "errorCode": "functionNotSupported"})
        return {"requestId": request_id, "payload": {"commands": commands}}

    return JSONResponse(_google_error(request_id, "notSupported", f"Unsupported intent: {intent}"))
