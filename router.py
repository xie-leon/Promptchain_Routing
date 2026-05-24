"""LLM routing: parse user questions into metric / factory / time filters."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from openai import OpenAI

import config

ROUTER_SYSTEM = """你是制造业 KPI 分析系统的意图路由助手。
根据用户自然语言问题，解析应执行的分析任务，并输出 JSON（不要输出其它文字）。

可选指标（metrics）仅能为：OEE、FPY
- OEE：设备综合效率、稼动率
- FPY：一次通过率、良率、合格率、质量率

规则：
1. metrics 为数组，可含 OEE、FPY 中的一个或两个；用户未明确指标但问「达标/分析」时默认 ["OEE", "FPY"]
2. factory_name：用户指定工厂时填入完整工厂名（必须从「已知工厂」列表中精确匹配）；未指定则为 null
3. year、month：用户指定年月时填整数，否则为 null
4. intent_summary：一句话概括用户意图（中文）

输出格式：
{
  "metrics": ["FPY"],
  "factory_name": "上海泰鸿",
  "year": null,
  "month": null,
  "intent_summary": "分析上海泰鸿的 FPY 达标情况"
}"""


@dataclass
class RoutePlan:
    metrics: list[str] = field(default_factory=lambda: ["OEE", "FPY"])
    factory_name: str | None = None
    year: int | None = None
    month: int | None = None
    intent_summary: str = ""
    source: str = "llm"  # llm | fallback | default

    def to_dict(self) -> dict:
        return {
            "metrics": self.metrics,
            "factory_name": self.factory_name,
            "year": self.year,
            "month": self.month,
            "intent_summary": self.intent_summary,
            "source": self.source,
        }


def _client(api_key: str) -> OpenAI:
    return OpenAI(api_key=api_key, base_url=config.DEEPSEEK_API_BASE)


def _normalize_metrics(raw: Any) -> list[str]:
    if not raw:
        return ["OEE", "FPY"]
    if isinstance(raw, str):
        raw = [raw]
    metrics = []
    for m in raw:
        key = str(m).upper().strip()
        if key in ("OEE", "FPY") and key not in metrics:
            metrics.append(key)
    return metrics or ["OEE", "FPY"]


def _match_factory(name: str | None, known: list[str]) -> str | None:
    if not name or not known:
        return None
    name = name.strip()
    if name in known:
        return name
    for k in known:
        if name in k or k in name:
            return k
    return None


def _fallback_route(question: str, known_factories: list[str]) -> RoutePlan:
    """Keyword-based fallback when LLM routing fails."""
    q = question.strip()
    metrics: list[str] = []
    if re.search(r"OEE|稼动|设备综合", q, re.I):
        metrics.append("OEE")
    if re.search(r"FPY|一次通过|良率|合格率|质量", q, re.I):
        metrics.append("FPY")
    if not metrics:
        metrics = ["OEE", "FPY"]

    factory = None
    for f in known_factories:
        if f in q:
            factory = f
            break

    year = None
    month = None
    ym = re.search(r"20(\d{2})[-年/](\d{1,2})", q)
    if ym:
        year = int("20" + ym.group(1))
        month = int(ym.group(2))
    else:
        m_only = re.search(r"(\d{1,2})\s*月", q)
        if m_only:
            month = int(m_only.group(1))

    return RoutePlan(
        metrics=metrics,
        factory_name=factory,
        year=year,
        month=month,
        intent_summary=f"（规则路由）{q[:80]}",
        source="fallback",
    )


def route_user_query(
    question: str,
    api_key: str,
    known_factories: list[str],
) -> RoutePlan:
    """Parse user question into a RoutePlan via LLM (with rule fallback)."""
    question = (question or "").strip()
    if not question:
        return RoutePlan(
            metrics=["OEE", "FPY"],
            intent_summary="未指定问题，分析全部工厂与 OEE、FPY 指标",
            source="default",
        )

    user_prompt = f"""已知工厂列表：{json.dumps(known_factories, ensure_ascii=False)}

用户问题：
{question}

请输出路由 JSON。"""

    try:
        client = _client(api_key)
        resp = client.chat.completions.create(
            model=config.DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": ROUTER_SYSTEM},
                {"role": "user", "content": user_prompt},
            ],
            response_format={"type": "json_object"},
        )
        data = json.loads(resp.choices[0].message.content or "{}")
        metrics = _normalize_metrics(data.get("metrics"))
        factory = _match_factory(data.get("factory_name"), known_factories)
        year = data.get("year")
        month = data.get("month")
        return RoutePlan(
            metrics=metrics,
            factory_name=factory,
            year=int(year) if year is not None else None,
            month=int(month) if month is not None else None,
            intent_summary=str(data.get("intent_summary") or question),
            source="llm",
        )
    except Exception:
        plan = _fallback_route(question, known_factories)
        plan.factory_name = _match_factory(plan.factory_name, known_factories)
        return plan
