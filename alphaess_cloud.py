"""AlphaESS OpenAPI monitoring adapter.

This module intentionally implements monitoring only. It does not call undocumented
mobile-app endpoints or bypass AlphaESS API write quotas.
"""
from __future__ import annotations

import asyncio
import importlib
from typing import Any


class AlphaESSUnavailable(RuntimeError):
    pass


def _extract(obj: Any, *names: str, default: Any = None) -> Any:
    for name in names:
        if isinstance(obj, dict) and name in obj:
            return obj[name]
        if hasattr(obj, name):
            return getattr(obj, name)
    return default


class AlphaESSDriver:
    def __init__(self, app_id: str, app_secret: str, sys_sn: str):
        self.app_id, self.app_secret, self.sys_sn = app_id, app_secret, sys_sn

    def _fetch_sync(self) -> dict[str, Any]:
        try:
            module = importlib.import_module("alphaess.alphaess")
            client = module.alphaess(self.app_id, self.app_secret)
            raw = client.getLastPowerData(self.sys_sn)
        except Exception as exc:
            raise AlphaESSUnavailable(f"AlphaESS OpenAPI request failed: {exc}") from exc

        if isinstance(raw, dict):
            payload = raw.get("data", raw)
            if isinstance(payload, list):
                payload = payload[0] if payload else {}
        elif isinstance(raw, list):
            payload = raw[0] if raw else {}
        else:
            payload = raw

        return {
            "soc": _extract(payload, "soc", "SOC"),
            "pbat": _extract(payload, "pbat", "Pbat"),
            "ppv": _extract(payload, "ppv", "Ppv"),
            "pgrid": _extract(payload, "pgrid", "Pgrid"),
            "pload": _extract(payload, "pload", "Pload"),
            "raw": payload if isinstance(payload, dict) else str(payload),
        }

    async def get_live_data(self) -> dict[str, Any]:
        return await asyncio.to_thread(self._fetch_sync)


def make_driver(config: dict[str, Any]) -> AlphaESSDriver:
    required = ("ALPHAESS_APP_ID", "ALPHAESS_APP_SECRET", "ALPHAESS_SYS_SN")
    missing = [key for key in required if not config.get(key)]
    if missing:
        raise AlphaESSUnavailable("Missing configuration: " + ", ".join(missing))
    return AlphaESSDriver(*(config[k] for k in required))
