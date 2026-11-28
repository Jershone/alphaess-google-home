"""Encrypted, atomic local configuration storage."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

CONFIG_PATH = Path(os.getenv("CONFIG_PATH", "config.enc"))


def _fernet(secret: str) -> Fernet:
    if not secret or len(secret) < 24:
        raise ValueError("AUTH_SECRET must contain at least 24 characters.")
    key = hashlib.sha256(("alphaess-bridge:" + secret).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def load_config(secret: str) -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        return {}
    try:
        token = CONFIG_PATH.read_bytes()
        return json.loads(_fernet(secret).decrypt(token).decode("utf-8"))
    except InvalidToken as exc:
        raise ValueError("Encrypted config cannot be decrypted. Check AUTH_SECRET.") from exc


def save_config(secret: str, values: dict[str, Any]) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    token = _fernet(secret).encrypt(
        json.dumps(values, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    )
    fd, tmp_name = tempfile.mkstemp(dir=str(CONFIG_PATH.parent), prefix=".config-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(token)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, CONFIG_PATH)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
