"""Filter KPI records by factory / year / month."""


def filter_records(
    records: list[dict],
    *,
    factory_name: str | None = None,
    year: int | None = None,
    month: int | None = None,
) -> list[dict]:
    result = records
    if factory_name:
        result = [r for r in result if r.get("factory_name") == factory_name]
    if year is not None:
        result = [r for r in result if r.get("year") == year]
    if month is not None:
        result = [r for r in result if r.get("month") == month]
    return result


def list_factories(records: list[dict]) -> list[str]:
    return sorted({r.get("factory_name", "") for r in records if r.get("factory_name")})


def build_filtered_payload(metric_key: str, records: list[dict]) -> dict:
    return {"metric": metric_key, "total": len(records), "data": records}
