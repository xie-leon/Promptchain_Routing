# OEE / FPY Prompt Chaining 分析系统

从 API 分别拉取 `/api/oee` 与 `/api/fpy` 数据。用户以自然语言提问后，**LLM Router** 解析工厂/指标/时间范围，再对选定指标**独立**执行三步 Prompt Chain（DeepSeek），生成达标报告与柱状图。

- **OEE** 默认目标：85%
- **FPY** 默认目标：99.2%

## 安装

```bash
cd g:\100_Python\PromptChaining
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

在 `.env` 中填入 `DEEPSEEK_API_KEY`。

## 运行

**一键启动（推荐）**：双击 [`start.bat`](start.bat)，或在项目目录执行：

```bat
start.bat
```

脚本会自动创建虚拟环境、安装依赖并启动 Gradio。首次运行若缺少 `.env`，会从 `.env.example` 复制，请填入 `DEEPSEEK_API_KEY` 后再次运行。

手动启动：

```bash
.venv\Scripts\activate
python app.py
```

浏览器打开终端显示的 Gradio 地址：

- **智能分析（LLM 路由）**：输入问题，如「上海泰鸿 FPY 达标情况」
- **全量分析**：不经过路由，分析全部工厂与 OEE、FPY

## 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `DEEPSEEK_API_KEY` | DeepSeek API 密钥 | （必填） |
| `DEEPSEEK_API_BASE` | API Base URL | `https://api.deepseek.com` |
| `DEEPSEEK_MODEL` | 模型名 | `deepseek-chat` |
| `KPI_API_BASE` | API 根地址 | ngrok 地址 |
| `OEE_TARGET` | OEE 达标阈值（小数） | `0.85` |
| `FPY_TARGET` | FPY 达标阈值（小数） | `0.992` |

## 项目结构

- `router.py` — LLM 意图路由（工厂 / 指标 / 年月）
- `filters.py` — 按路由结果筛选记录
- `api_client.py` — 拉取 `/api/oee`、`/api/fpy`
- `analyzer.py` — OEE / FPY 独立确定性筛选
- `prompts.py` — 三步 Prompt 模板
- `chain.py` — LLM 链式调用
- `charts.py` — OEE / FPY 分组柱状图（含各自目标参考线）
- `app.py` — Gradio Web 界面
