"""Application configuration and settings storage.

The API key is never hard-coded in the APK. It is either:
- entered by the user at runtime and stored in the private application folder, or
- kept server-side when the application uses the backend proxy mode.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
from typing import Any, Dict, Optional

APP_NAME = "Trading AI Analyst"
APP_VERSION = "1.0.0"
PACKAGE_NAME = "com.laurent.tradingaianalyst"
DISCLAIMER = (
    "Trading AI Analyst est un outil d'analyse et d'aide à la décision. "
    "Il n'exécute aucun ordre, ne se connecte à aucun compte de trading et "
    "ne garantit aucun profit. Toutes les décisions restent manuelles."
)

DEFAULT_SETTINGS: Dict[str, Any] = {
    "ai_mode": "direct",  # direct | backend
    "api_base_url": "https://api.openai.com/v1",
    "api_model": "gpt-4o-mini",
    "backend_url": "",
    "default_risk_pct": 0.5,
    "account_balance": 1000.0,
    "account_currency": "USD",
    "language": "fr",
    "max_history": 500,
    "pdf_context_chars": 6000,
    "request_timeout": 90,
}


def is_android() -> bool:
    return "ANDROID_ARGUMENT" in os.environ or "ANDROID_PRIVATE" in os.environ


def app_data_dir() -> str:
    override = os.environ.get("TRADING_AI_DATA_DIR")
    if override:
        base = override
    elif is_android():
        try:
            from android.storage import app_storage_path  # type: ignore

            base = os.path.join(app_storage_path(), "trading_ai_analyst")
        except Exception:
            base = os.path.join(os.path.expanduser("~"), "trading_ai_analyst")
    elif sys.platform.startswith("win"):
        base = os.path.join(
            os.environ.get("APPDATA", os.path.expanduser("~")),
            "TradingAIAnalyst",
        )
    else:
        base = os.path.join(
            os.environ.get("XDG_DATA_HOME", os.path.join(os.path.expanduser("~"), ".local", "share")),
            "trading_ai_analyst",
        )
    os.makedirs(base, exist_ok=True)
    return base


def subdir(name: str) -> str:
    path = os.path.join(app_data_dir(), name)
    os.makedirs(path, exist_ok=True)
    return path


def settings_path() -> str:
    return os.path.join(app_data_dir(), "settings.json")


def secrets_path() -> str:
    return os.path.join(app_data_dir(), "secrets.json")


def _atomic_write(path: str, data: str, private: bool = False) -> None:
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if private:
            try:
                os.chmod(tmp, 0o600)
            except OSError:
                pass
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


class Settings:
    """Thread-safe JSON settings with a separate secrets file."""

    def __init__(self, path: Optional[str] = None, secret_path: Optional[str] = None):
        self.path = path or settings_path()
        self.secret_path = secret_path or secrets_path()
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = dict(DEFAULT_SETTINGS)
        self._secrets: Dict[str, str] = {}
        self.load()

    def load(self) -> None:
        with self._lock:
            self._data = dict(DEFAULT_SETTINGS)
            if os.path.exists(self.path):
                try:
                    with open(self.path, "r", encoding="utf-8") as handle:
                        loaded = json.load(handle)
                    if isinstance(loaded, dict):
                        self._data.update(loaded)
                except (OSError, ValueError):
                    pass
            self._secrets = {}
            if os.path.exists(self.secret_path):
                try:
                    with open(self.secret_path, "r", encoding="utf-8") as handle:
                        loaded = json.load(handle)
                    if isinstance(loaded, dict):
                        self._secrets = {k: v for k, v in loaded.items() if isinstance(v, str)}
                except (OSError, ValueError):
                    pass

    def save(self) -> None:
        with self._lock:
            _atomic_write(self.path, json.dumps(self._data, indent=2, ensure_ascii=False))
            _atomic_write(
                self.secret_path,
                json.dumps(self._secrets, indent=2, ensure_ascii=False),
                private=True,
            )

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._data.get(key, DEFAULT_SETTINGS.get(key, default))

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._data[key] = value

    def update(self, values: Dict[str, Any]) -> None:
        with self._lock:
            self._data.update(values)

    def as_dict(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._data)

    def get_api_key(self) -> str:
        with self._lock:
            return self._secrets.get("api_key", "")

    def set_api_key(self, value: str) -> None:
        with self._lock:
            self._secrets["api_key"] = (value or "").strip()

    def get_backend_token(self) -> str:
        with self._lock:
            return self._secrets.get("backend_token", "")

    def set_backend_token(self, value: str) -> None:
        with self._lock:
            self._secrets["backend_token"] = (value or "").strip()

    def clear_secrets(self) -> None:
        with self._lock:
            self._secrets = {}
            self.save()

    def is_ai_configured(self) -> bool:
        if self.get("ai_mode") == "backend":
            return bool(self.get("backend_url"))
        return bool(self.get_api_key())
