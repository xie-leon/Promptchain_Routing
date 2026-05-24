"""Per-metric prompt chains (OEE and FPY run independently)."""

import json
from typing import Any

from openai import OpenAI

import config
from analyzer import (
    build_validation_summary,
    failures_to_table,
    find_below_target,
    format_failure_row,
    validation_summary_text,
)
from prompts import STEP1_USER, STEP3_USER, step1_system, step2_system, step2_user, step3_system

METRIC_CONFIG = {
    "OEE": {"percent_field": "oee_percent"},
    "FPY": {"percent_field": "fpy_percent"},
}


def _client(api_key: str) -> OpenAI:
    return OpenAI(api_key=api_key, base_url=config.DEEPSEEK_API_BASE)


def _chat(
    client: OpenAI,
    system: str,
    user: str,
    *,
    json_mode: bool = False,
) -> str:
    kwargs: dict[str, Any] = {
        "model": config.DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    resp = client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content or ""


def run_metric_chain(
    metric_key: str,
    raw_payload: dict,
    records: list[dict],
    api_key: str,
    threshold: float,
) -> dict:
    """
    Run a full 3-step prompt chain for one metric (OEE or FPY).

    Returns dict with step_outputs, report, validation, failure_table.
    """
    if metric_key not in METRIC_CONFIG:
        raise ValueError(f"Unsupported metric: {metric_key}")

    percent_field = METRIC_CONFIG[metric_key]["percent_field"]
    target_percent = round(threshold * 100, 2)
    client = _client(api_key)
    raw_json = json.dumps(raw_payload, ensure_ascii=False, indent=2)

    step1_text = _chat(
        client,
        step1_system(metric_key, percent_field),
        STEP1_USER.format(raw_json=raw_json),
        json_mode=True,
    )
    step1 = json.loads(step1_text)

    step2_text = _chat(
        client,
        step2_system(metric_key, percent_field),
        step2_user(metric_key).format(
            step1_json=json.dumps(step1, ensure_ascii=False, indent=2),
            target_percent=target_percent,
        ),
        json_mode=True,
    )
    try:
        step2 = json.loads(step2_text)
    except json.JSONDecodeError:
        python_failures = find_below_target(records, threshold, metric_key)
        step2 = {
            "metric": metric_key,
            "target_percent": target_percent,
            "failures": [format_failure_row(r, metric_key) for r in python_failures],
            "_fallback": True,
        }

    python_failures = find_below_target(records, threshold, metric_key)
    llm_failures = step2.get("failures", [])
    validation = build_validation_summary(
        python_failures, llm_failures, threshold, metric_key
    )
    validation_json = validation_summary_text(validation)

    report = _chat(
        client,
        step3_system(metric_key, target_percent),
        STEP3_USER.format(
            step2_json=json.dumps(step2, ensure_ascii=False, indent=2),
            validation_json=validation_json,
        ),
        json_mode=False,
    )

    return {
        "metric": metric_key,
        "step_outputs": {"step1": step1, "step2": step2, "step3": report},
        "report": report,
        "validation": validation,
        "failure_table": failures_to_table(python_failures, metric_key),
    }


def run_full_chain(
    metrics_data: dict[str, dict],
    api_key: str,
    thresholds: dict[str, float],
) -> dict[str, dict]:
    """Run independent chains for each metric in metrics_data."""
    results = {}
    for metric_key, payload in metrics_data.items():
        from api_client import get_records

        records = get_records(payload)
        results[metric_key] = run_metric_chain(
            metric_key,
            payload,
            records,
            api_key,
            thresholds[metric_key],
        )
    return results


# Backward-compatible alias
def run_chain(
    raw_payload: dict,
    records: list[dict],
    api_key: str,
    threshold: float,
) -> tuple[dict, str, dict, list[list]]:
    result = run_metric_chain("OEE", raw_payload, records, api_key, threshold)
    return (
        result["step_outputs"],
        result["report"],
        result["validation"],
        result["failure_table"],
    )
