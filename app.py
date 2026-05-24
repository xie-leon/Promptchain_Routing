"""Gradio UI with LLM routing + OEE / FPY prompt chaining."""

import os

os.environ.setdefault("NO_PROXY", "localhost,127.0.0.1")
os.environ.setdefault("no_proxy", "localhost,127.0.0.1")

import json

import gradio as gr
from openai import APIConnectionError, AuthenticationError

import config
from analyzer import (
    build_validation_summary,
    failures_to_table,
    find_below_target,
    get_metric_value,
    normalize_records,
)
from api_client import fetch_all_metrics, get_records
from chain import run_metric_chain
from charts import plot_fpy_barchart, plot_oee_barchart
from filters import build_filtered_payload, filter_records, list_factories
from router import RoutePlan, route_user_query


def _merge_reports(results: dict[str, dict], validations: dict[str, dict]) -> str:
    parts = []
    for metric, r in results.items():
        v = validations[metric]
        note = (
            f"**{metric} 校验**：LLM 与 Python 结果一致"
            if v["consistent"]
            else f"**{metric} 校验**：不一致，未达标明细以 Python 为准"
        )
        parts.append(r["report"])
        parts.append(f"\n---\n\n*{note}*\n")
    return "\n\n".join(parts)


def _format_route_status(plan: RoutePlan) -> str:
    scope = []
    if plan.factory_name:
        scope.append(f"工厂={plan.factory_name}")
    if plan.year:
        scope.append(f"年={plan.year}")
    if plan.month:
        scope.append(f"月={plan.month}")
    scope_txt = "，".join(scope) if scope else "全部工厂、全部月份"
    return (
        f"路由（{plan.source}）：指标={','.join(plan.metrics)}；{scope_txt}\n"
        f"意图：{plan.intent_summary}"
    )


def _analyze_with_plan(
    plan: RoutePlan,
    api_base: str,
    oee_target_percent: float,
    fpy_target_percent: float,
    api_key: str,
    *,
    use_llm: bool = True,
) -> tuple:
    thresholds = {
        "OEE": oee_target_percent / 100.0,
        "FPY": fpy_target_percent / 100.0,
    }
    target_percents = {
        "OEE": oee_target_percent,
        "FPY": fpy_target_percent,
    }

    try:
        raw_metrics = fetch_all_metrics(api_base)
    except Exception as exc:
        raise gr.Error(f"KPI API 请求失败: {exc}") from exc

    results: dict[str, dict] = {}
    filtered_records: dict[str, list[dict]] = {}

    for metric_key in plan.metrics:
        if metric_key not in raw_metrics:
            continue
        records = normalize_records(
            filter_records(
                get_records(raw_metrics[metric_key]),
                factory_name=plan.factory_name,
                year=plan.year,
                month=plan.month,
            ),
            metric_key,
        )
        if not records:
            raise gr.Error(
                f"筛选后无 {metric_key} 数据（工厂={plan.factory_name or '全部'}，"
                f"年={plan.year or '全部'}，月={plan.month or '全部'}）"
            )
        filtered_records[metric_key] = records
        payload = build_filtered_payload(metric_key, records)
        th = thresholds[metric_key]

        if use_llm:
            results[metric_key] = run_metric_chain(
                metric_key, payload, records, api_key, th
            )
        else:
            failures = find_below_target(records, th, metric_key)
            target_pct = round(th * 100, 2)
            if failures:
                lines = [
                    f"## {metric_key} 达标分析报告（仅 Python 校验）\n",
                    "### 未达标记录\n",
                ]
                for r in failures:
                    val = round(get_metric_value(r, metric_key) * 100, 2)
                    lines.append(
                        f"- {r['factory_name']} {r['year']}-{r['month']:02d}: {val}%"
                    )
                report = "\n".join(lines)
            else:
                report = (
                    f"## {metric_key} 达标分析报告（仅 Python 校验）\n\n"
                    f"全部记录均达到 {target_pct}% {metric_key} 目标。"
                )
            validation = build_validation_summary(failures, [], th, metric_key)
            results[metric_key] = {
                "report": report,
                "validation": validation,
                "failure_table": failures_to_table(failures, metric_key),
                "step_outputs": {"offline": True, "records_total": len(records)},
            }

    validations = {m: results[m]["validation"] for m in results}
    combined_report = (
        f"### 分析范围\n\n{_format_route_status(plan)}\n\n---\n\n"
        + _merge_reports(results, validations)
    )

    chart_oee = (
        gr.update(
            value=plot_oee_barchart(filtered_records["OEE"], target_percents["OEE"]),
            visible=True,
        )
        if "OEE" in filtered_records
        else gr.update(visible=False)
    )
    chart_fpy = (
        gr.update(
            value=plot_fpy_barchart(filtered_records["FPY"], target_percents["FPY"]),
            visible=True,
        )
        if "FPY" in filtered_records
        else gr.update(visible=False)
    )

    chain_debug = json.dumps(
        {
            "route": plan.to_dict(),
            "chains": {
                m: {
                    "step_outputs": results[m].get("step_outputs"),
                    "validation": results[m]["validation"],
                }
                for m in results
            },
        },
        ensure_ascii=False,
        indent=2,
    )

    status_parts = [_format_route_status(plan)]
    for m in results:
        v = validations[m]
        status_parts.append(
            f"{m}: Python 未达标 {v['python_count']} 条"
            + ("" if v["consistent"] else "（与 LLM 不一致）")
        )

    return (
        chart_oee,
        chart_fpy,
        combined_report,
        results.get("OEE", {}).get("failure_table", []),
        results.get("FPY", {}).get("failure_table", []),
        chain_debug,
        "；".join(status_parts),
    )


def run_routed_analysis(
    question: str,
    api_base: str,
    oee_target_percent: float,
    fpy_target_percent: float,
    api_key: str,
):
    key = (api_key or config.DEEPSEEK_API_KEY).strip()
    if not key:
        raise gr.Error("请填写 DeepSeek API Key，或在 .env 中设置 DEEPSEEK_API_KEY")

    try:
        raw = fetch_all_metrics(api_base)
    except Exception as exc:
        raise gr.Error(f"KPI API 请求失败: {exc}") from exc

    known = sorted(
        set(list_factories(get_records(raw["OEE"])))
        | set(list_factories(get_records(raw["FPY"])))
    )
    plan = route_user_query(question, key, known)

    try:
        return _analyze_with_plan(
            plan, api_base, oee_target_percent, fpy_target_percent, key, use_llm=True
        )
    except (APIConnectionError, AuthenticationError) as exc:
        out = _analyze_with_plan(
            plan, api_base, oee_target_percent, fpy_target_percent, key, use_llm=False
        )
        *rest, status = out
        return (*rest, f"LLM 调用失败（{exc}），已回退至 Python 校验。{status}")


def run_full_analysis(
    api_base: str,
    oee_target_percent: float,
    fpy_target_percent: float,
    api_key: str,
):
    """Analyze all factories and both metrics (no routing)."""
    plan = RoutePlan(
        metrics=["OEE", "FPY"],
        intent_summary="全量分析：全部工厂、OEE 与 FPY",
        source="default",
    )
    key = (api_key or config.DEEPSEEK_API_KEY).strip()
    if not key:
        raise gr.Error("请填写 DeepSeek API Key，或在 .env 中设置 DEEPSEEK_API_KEY")
    try:
        return _analyze_with_plan(
            plan, api_base, oee_target_percent, fpy_target_percent, key, use_llm=True
        )
    except (APIConnectionError, AuthenticationError) as exc:
        out = _analyze_with_plan(
            plan, api_base, oee_target_percent, fpy_target_percent, key, use_llm=False
        )
        *rest, status = out
        return (*rest, f"LLM 调用失败（{exc}），已回退至 Python 校验。{status}")


def build_ui() -> gr.Blocks:
    with gr.Blocks(title="KPI Prompt Chaining 分析") as demo:
        gr.Markdown(
            "# OEE / FPY Prompt Chaining 分析系统\n"
            "输入自然语言问题，由 **LLM Router** 解析工厂与指标，再调用独立 Prompt Chain 生成达标报告。"
        )

        user_question = gr.Textbox(
            label="分析问题（自然语言）",
            placeholder="例如：查询上海泰鸿 2026 年 FPY 达标情况 / 台州泰鸿 OEE 是否达标",
            lines=2,
        )

        with gr.Row():
            api_base = gr.Textbox(label="API Base URL", value=config.KPI_API_BASE)
            oee_target_pct = gr.Number(
                label="OEE 目标 (%)",
                value=config.OEE_TARGET * 100,
                minimum=1,
                maximum=100,
            )
            fpy_target_pct = gr.Number(
                label="FPY 目标 (%)",
                value=config.FPY_TARGET * 100,
                minimum=90,
                maximum=100,
                precision=2,
            )
            api_key = gr.Textbox(
                label="DeepSeek API Key",
                type="password",
                placeholder="留空则使用 .env",
            )

        with gr.Row():
            route_btn = gr.Button("智能分析（LLM 路由）", variant="primary")
            full_btn = gr.Button("全量分析（OEE + FPY）")

        gr.Markdown(
            "**示例问题**：\n"
            "- `上海泰鸿的 FPY 哪些月份未达标？`\n"
            "- `分析台州泰鸿 OEE`\n"
            "- `2026年3月 两家工厂 FPY 和 OEE 达标情况`"
        )

        with gr.Tabs():
            with gr.Tab("分析报告"):
                chart_oee = gr.Plot(label="OEE 柱状图")
                chart_fpy = gr.Plot(label="FPY 柱状图")
                report_out = gr.Markdown()
            with gr.Tab("未达标明细"):
                with gr.Row():
                    failure_oee = gr.Dataframe(
                        headers=["工厂", "年", "月", "OEE (%)"],
                        datatype=["str", "number", "number", "number"],
                        row_count=(1, "dynamic"),
                        column_count=4,
                        label="OEE 未达标",
                    )
                    failure_fpy = gr.Dataframe(
                        headers=["工厂", "年", "月", "FPY (%)"],
                        datatype=["str", "number", "number", "number"],
                        row_count=(1, "dynamic"),
                        column_count=4,
                        label="FPY 未达标",
                    )
            with gr.Tab("路由与 Chain"):
                chain_out = gr.Code(language="json", label="路由结果 / 各指标 Chain 输出")

        status_out = gr.Textbox(label="状态", interactive=False, lines=3)

        outputs = [
            chart_oee,
            chart_fpy,
            report_out,
            failure_oee,
            failure_fpy,
            chain_out,
            status_out,
        ]

        route_btn.click(
            fn=run_routed_analysis,
            inputs=[user_question, api_base, oee_target_pct, fpy_target_pct, api_key],
            outputs=outputs,
        )
        full_btn.click(
            fn=run_full_analysis,
            inputs=[api_base, oee_target_pct, fpy_target_pct, api_key],
            outputs=outputs,
        )

    return demo


if __name__ == "__main__":
    demo = build_ui()
    print("\n服务启动中，请稍候...")
    print("启动完成后请在浏览器访问: http://127.0.0.1:7861\n")
    demo.launch(
        server_name="127.0.0.1",
        server_port=7861,
        share=False,
        inbrowser=False,
    )
