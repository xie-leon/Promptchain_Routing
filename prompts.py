"""Prompt templates for per-metric prompt chains (OEE / FPY independent)."""


def step1_system(metric_key: str, percent_field: str) -> str:
    return f"""你是制造业 KPI 数据分析助手。
任务：将 API 返回的原始 JSON 转为结构化记录列表。
规则：
- 指标为 {metric_key}，字段 {metric_key} 为小数（0.932 表示 93.2%），需转换为 {percent_field}（百分数，保留两位小数）
- 不得遗漏任何 data 中的记录
- 仅输出合法 JSON，格式如下：
{{"metric": "{metric_key}", "records": [{{"factory_name": "工厂名", "year": 2026, "month": 1, "{percent_field}": 93.2}}]}}"""


STEP1_USER = """原始 API 数据：
{raw_json}

请输出结构化 JSON。"""


def step2_system(metric_key: str, percent_field: str) -> str:
    return f"""你是 {metric_key} 达标分析助手。
任务：从结构化记录中筛选 {percent_field} 严格小于目标阈值的未达标记录。
规则：
- 仅包含未达标记录
- 若全部达标，failures 为空数组
- 仅输出合法 JSON，格式如下：
{{"metric": "{metric_key}", "target_percent": 85, "failures": [{{"factory_name": "工厂名", "year": 2026, "month": 3, "{percent_field}": 82.5}}]}}"""


def step2_user(metric_key: str) -> str:
    return f"""结构化数据（{metric_key}）：
{{step1_json}}

目标 {metric_key} 阈值：{{target_percent}}%

请输出未达标记录 JSON。"""


def step3_system(metric_key: str, target_percent: float) -> str:
    return f"""你是制造业运营报告撰写助手。
任务：根据 {metric_key} 达标分析结果与 Python 校验摘要，撰写中文 Markdown 分析报告。
报告须包含：
1. 标题：{metric_key} 达标分析报告
2. 分析范围（涉及工厂、时间范围）
3. 目标 {metric_key} 阈值：{target_percent}%
4. 工厂达成率统计（表格：工厂、达标总数、未达标总数、达标占比）
5. 未达标清单（表格：工厂、年月、实际 {metric_key}%）；若无未达标，明确写「全部工厂在所有月份均达到 {target_percent}% {metric_key} 目标」
6. 说明：{metric_key} 柱状图已由系统在报告页面对应区域自动生成
7. 校验一致性说明（若校验不一致，注明以 Python 校验为准）
语气简洁、专业。仅分析 {metric_key}，不要混入其他指标。"""


STEP3_USER = """达标分析结果（LLM Step 2）：
{step2_json}

Python 校验摘要：
{validation_json}

请输出 Markdown 报告。"""
