@echo off
chcp 65001 >nul
title OEE Prompt Chaining 分析系统
cd /d "%~dp0"

echo ========================================
echo   OEE Prompt Chaining 分析系统
echo ========================================
echo.

:: 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.10+
    pause
    exit /b 1
)

:: 创建虚拟环境（首次运行）
if not exist ".venv\Scripts\python.exe" (
    echo [1/3] 首次运行：创建虚拟环境 .venv ...
    python -m venv .venv
    if errorlevel 1 (
        echo [错误] 创建虚拟环境失败
        pause
        exit /b 1
    )
    echo       完成。
) else (
    echo [1/3] 虚拟环境已就绪
)

:: 安装/更新依赖
echo [2/3] 检查依赖包 ...
.venv\Scripts\pip install -r requirements.txt -q
if errorlevel 1 (
    echo [错误] 依赖安装失败，请检查网络连接
    pause
    exit /b 1
)
echo       完成。

:: 检查 .env
if not exist ".env" (
    echo [提示] 未找到 .env，正在从 .env.example 复制 ...
    copy /Y ".env.example" ".env" >nul
    echo       请编辑 .env 填入 DEEPSEEK_API_KEY 后重新运行。
    echo.
)

:: 绕过系统代理，避免 Gradio localhost 健康检查 502
set NO_PROXY=localhost,127.0.0.1,api.deepseek.com
set no_proxy=localhost,127.0.0.1,api.deepseek.com

:: 启动 Gradio
echo [3/3] 启动 Web 界面 ...
echo       启动后请在浏览器访问: http://127.0.0.1:7860
echo       按 Ctrl+C 可停止服务
echo ========================================
echo.
.venv\Scripts\python.exe app.py

if errorlevel 1 (
    echo.
    echo [错误] 程序异常退出
    pause
    exit /b 1
)

pause
