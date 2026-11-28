"""Async AlphaESS OpenAPI adapter with documented schedule controls only."""
from __future__ import annotations

import importlib
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import aiohttp


class AlphaESSUnavailable(RuntimeError):
    pass


class AlphaESSApiError(RuntimeError):
    def __init__(self, message: str, code: Any = None):
        super().__init__(message)
        self.code = code


class _ResponseProxy:
    """Capture the official SDK's POST envelope before its wrapper discards errors."""
    def __init__(self, response: aiohttp.ClientResponse, recorder: "_RecordingSession"):
        self._response = response
        self._recorder = recorder

    def __getattr__(self, name: str):
        return getattr(self._response, name)

    async def json(self, *args, **kwargs):
        payload = await self._response.json(*args, **kwargs)
        self._recorder.last_payload = payload
        return payload


class _RecordingSession:
    """Small aiohttp session proxy; GETs pass through and POST envelopes are recorded."""
    def __init__(self, session: aiohttp.ClientSession):
        self._session = session
        self.last_payload: Any = None

    async def post(self, *args, **kwargs):
        self.last_payload = None
        response = await self._session.post(*args, **kwargs)
        return _ResponseProxy(response, self)

    def get(self, *args, **kwargs):
        return self._session.get(*args, **kwargs)


class AlphaESSDriver:
    def __init__(self, app_id: str, app_secret: str, sys_sn: str, timezone: str = "Europe/Amsterdam"):
        self.app_id = app_id
        self.app_secret = app_secret
        self.sys_sn = sys_sn
        self.timezone = timezone

    async def _run(self, operation):
        session = aiohttp.ClientSession()
        recording_session = _RecordingSession(session)
        try:
            module = importlib.import_module("alphaess.alphaess")
            client = module.alphaess(self.app_id, self.app_secret, session=recording_session)
            return await operation(client, recording_session)
        except AlphaESSApiError:
            raise
        except Exception as exc:
            raise AlphaESSUnavailable(f"AlphaESS OpenAPI request failed: {exc}") from exc
        finally:
            await session.close()

    async def get_live_data(self) -> dict[str, Any]:
        async def operation(client, _):
            raw = await client.getLastPowerData(self.sys_sn)
            if raw is None:
                raise AlphaESSApiError("AlphaESS returned no live power data.")
            payload = raw.get("data", raw) if isinstance(raw, dict) else raw
            if isinstance(payload, list):
                payload = payload[0] if payload else {}
            if not isinstance(payload, dict):
                raise AlphaESSApiError("AlphaESS returned an unexpected live-data format.")
            return {
                "soc": _extract(payload, "soc", "SOC"),
                "pbat": _extract(payload, "pbat", "Pbat"),
                "ppv": _extract(payload, "ppv", "Ppv"),
                "pgrid": _extract(payload, "pgrid", "Pgrid"),
                "pload": _extract(payload, "pload", "Pload"),
            }
        return await self._run(operation)

    async def _write_result(self, client, recorder):
        payload = recorder.last_payload
        if not isinstance(payload, dict):
            raise AlphaESSApiError(
                "AlphaESS returned no readable result. Check the service logs and your API permissions."
            )
        code = payload.get("code")
        message = payload.get("msg") or "AlphaESS rejected the request."
        extra = payload.get("expMsg")
        if str(code) != "200" or message != "Success":
            detail = f"AlphaESS API error {code}: {message}"
            if extra:
                detail += f" — {extra}"
            if str(code) == "6053":
                detail += " (polling rate limit; wait before retrying)"
            raise AlphaESSApiError(detail, code)
        return {"ok": True, "message": "AlphaESS accepted the setting.", "code": code}

    async def charge_now(self) -> dict[str, Any]:
        tz = ZoneInfo(self.timezone)
        now = datetime.now(tz)
        start = now.replace(minute=(now.minute // 15) * 15, second=0, microsecond=0)
        end = start + timedelta(minutes=60)
        if end.date() != start.date():
            raise AlphaESSApiError(
                "The next 60-minute window crosses midnight. Try again after midnight; "
                "the legacy two-period schedule cannot safely express this window."
            )
        start_15min = start.strftime("%H:%M")
        end_15min = end.strftime("%H:%M")

        async def operation(client, recorder):
            # The user explicitly requested this exact one-hour grid-charge schedule.
            await client.updateChargeConfigInfo(
                sysSn=self.sys_sn,
                batHighCap=100,
                gridCharge=1,
                timeChaf1=start_15min,
                timeChae1=end_15min,
                timeChaf2="00:00",
                timeChae2="00:00",
            )
            result = await self._write_result(client, recorder)
            result["window"] = {"start": start_15min, "end": end_15min, "timezone": self.timezone}
            return result
        return await self._run(operation)

    async def stop_charging(self) -> dict[str, Any]:
        async def operation(client, recorder):
            await client.updateChargeConfigInfo(
                sysSn=self.sys_sn,
                batHighCap=100,
                gridCharge=0,
                timeChaf1="00:00",
                timeChae1="00:00",
                timeChaf2="00:00",
                timeChae2="00:00",
            )
            return await self._write_result(client, recorder)
        return await self._run(operation)

    async def set_discharge_enabled(self, enabled: bool) -> dict[str, Any]:
        async def operation(client, recorder):
            current = await client.getDisChargeConfigInfo(self.sys_sn)
            if not isinstance(current, dict):
                raise AlphaESSApiError(
                    "Could not read the current discharge schedule; refusing to overwrite unknown settings."
                )
            required = ("batUseCap", "timeDisf1", "timeDise1", "timeDisf2", "timeDise2")
            missing = [field for field in required if field not in current]
            if missing:
                raise AlphaESSApiError(
                    "Current discharge settings are incomplete (" + ", ".join(missing) +
                    "); refusing to replace the schedule."
                )
            await client.updateDisChargeConfigInfo(
                sysSn=self.sys_sn,
                batUseCap=current["batUseCap"],
                ctrDis=1 if enabled else 0,
                timeDisf1=current["timeDisf1"],
                timeDise1=current["timeDise1"],
                timeDisf2=current["timeDisf2"],
                timeDise2=current["timeDise2"],
            )
            return await self._write_result(client, recorder)
        return await self._run(operation)

    async def get_charge_config(self) -> dict[str, Any]:
        async def operation(client, _):
            data = await client.getChargeConfigInfo(self.sys_sn)
            if not isinstance(data, dict):
                raise AlphaESSApiError("Could not read the current charge configuration.")
            return data
        return await self._run(operation)

    async def get_discharge_config(self) -> dict[str, Any]:
        async def operation(client, _):
            data = await client.getDisChargeConfigInfo(self.sys_sn)
            if not isinstance(data, dict):
                raise AlphaESSApiError("Could not read the current discharge configuration.")
            return data
        return await self._run(operation)


def _extract(obj: Any, *names: str, default: Any = None) -> Any:
    for name in names:
        if isinstance(obj, dict) and name in obj:
            return obj[name]
        if hasattr(obj, name):
            return getattr(obj, name)
    return default


def make_driver(config: dict[str, Any]) -> AlphaESSDriver:
    required = ("ALPHAESS_APP_ID", "ALPHAESS_APP_SECRET", "ALPHAESS_SYS_SN")
    missing = [key for key in required if not config.get(key)]
    if missing:
        raise AlphaESSUnavailable("Missing configuration: " + ", ".join(missing))
    return AlphaESSDriver(
        config["ALPHAESS_APP_ID"], config["ALPHAESS_APP_SECRET"],
        config["ALPHAESS_SYS_SN"], config.get("TIMEZONE", "Europe/Amsterdam")
    )
