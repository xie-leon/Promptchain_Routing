"""Fetch OEE and FPY data from the remote API."""

import requests

_NGROK_HEADERS = {"ngrok-skip-browser-warning": "true"}


def fetch_metric(base_url: str, path: str) -> dict:
    """Fetch JSON from {base_url}{path} (e.g. /api/oee, /api/fpy)."""
    url = f"{base_url.rstrip('/')}{path}"
    resp = requests.get(url, headers=_NGROK_HEADERS, timeout=30)
    resp.raise_for_status()
    return resp.json()


def fetch_oee(base_url: str) -> dict:
    return fetch_metric(base_url, "/api/oee")


def fetch_fpy(base_url: str) -> dict:
    return fetch_metric(base_url, "/api/fpy")


def fetch_all_metrics(base_url: str) -> dict[str, dict]:
    """Fetch OEE and FPY payloads independently."""
    return {
        "OEE": fetch_oee(base_url),
        "FPY": fetch_fpy(base_url),
    }


def get_records(payload: dict) -> list[dict]:
    """Extract the data list from the API response."""
    return payload.get("data", [])
