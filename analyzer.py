"""Deterministic OEE / FPY compliance analysis (independent per metric)."""

import json

# API 可能返回 FTY，对外统一按 FPY 处理
METRIC_FIELD_ALIASES: dict[str, list[str]] = {
    "OEE": ["OEE"],
    "FPY": ["FPY", "FTY"],
}


def get_metric_value(record: dict, metric_key: str) -> float:
    for field in METRIC_FIELD_ALIASES.get(metric_key, [metric_key]):
        if field in record:
            return float(record[field])
    return 0.0


def normalize_record(record: dict, metric_key: str) -> dict:
    """Ensure canonical metric field name on each record."""
    row = dict(record)
    if metric_key not in row:
        for field in METRIC_FIELD_ALIASES.get(metric_key, []):
            if field in row:
                row[metric_key] = row[field]
                break
    return row


def normalize_records(records: list[dict], metric_key: str) -> list[dict]:
    return [normalize_record(r, metric_key) for r in records]


def find_below_target(
    records: list[dict],
    threshold: float,
    metric_key: str,
) -> list[dict]:
    """Return records where metric (decimal) is strictly below threshold."""
    return [
        r for r in records if get_metric_value(r, metric_key) < threshold
    ]


def format_failure_row(record: dict, metric_key: str) -> dict:
    val = get_metric_value(record, metric_key)
    return {
        "factory_name": record.get("factory_name", ""),
        "year": record.get("year", 0),
        "month": record.get("month", 0),
        "metric": metric_key,
        "value_percent": round(val * 100, 2),
    }


def failures_to_table(failures: list[dict], metric_key: str) -> list[list]:
    rows = []
    for r in failures:
        row = format_failure_row(r, metric_key)
        rows.append(
            [row["factory_name"], row["year"], row["month"], row["value_percent"]]
        )
    return rows


def build_validation_summary(
    python_failures: list[dict],
    llm_failures: list[dict],
    threshold: float,
    metric_key: str,
) -> dict:
    py_set = {
        (r.get("factory_name"), r.get("year"), r.get("month"))
        for r in python_failures
    }
    llm_set = {
        (r.get("factory_name"), r.get("year"), r.get("month")) for r in llm_failures
    }
    return {
        "metric": metric_key,
        "consistent": py_set == llm_set,
        "python_count": len(py_set),
        "llm_count": len(llm_set),
        "target_percent": round(threshold * 100, 2),
        "python_failures": [format_failure_row(r, metric_key) for r in python_failures],
        "llm_failures": llm_failures,
    }


def validation_summary_text(summary: dict) -> str:
    status = "一致" if summary["consistent"] else "不一致（请以 Python 校验结果为准）"
    return json.dumps(
        {
            "metric": summary["metric"],
            "validation": status,
            "target_percent": summary["target_percent"],
            "python_failure_count": summary["python_count"],
            "llm_failure_count": summary["llm_count"],
            "python_failures": summary["python_failures"],
        },
        ensure_ascii=False,
        indent=2,
    )
