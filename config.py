"""Global configuration loaded from environment variables."""

import os

from dotenv import load_dotenv

# 避免 HTTP 代理干扰 localhost 与 DeepSeek API
os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1,api.deepseek.com")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1,api.deepseek.com")

load_dotenv()


def _env_or_default(key: str, default: str) -> str:
    raw = os.getenv(key)
    if raw is None:
        return default
    stripped = raw.strip()
    return stripped if stripped else default


def _env_float(key: str, default: float) -> float:
    raw = os.getenv(key)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError:
        return default


DEEPSEEK_API_KEY = _env_or_default("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_BASE = _env_or_default("DEEPSEEK_API_BASE", "https://api.deepseek.com").rstrip("/")
DEEPSEEK_MODEL = _env_or_default("DEEPSEEK_MODEL", "deepseek-chat")

KPI_API_BASE = _env_or_default(
    "KPI_API_BASE", "https://reoccur-confined-skied.ngrok-free.dev"
).rstrip("/")

OEE_TARGET = _env_float("OEE_TARGET", 0.85)
FPY_TARGET = _env_float("FPY_TARGET", 0.992)
