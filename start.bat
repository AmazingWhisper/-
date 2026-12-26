@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ==================================================
echo   基于大模型API的投诉建议智能工单管理系统
echo ==================================================

if not exist "frontend\dist\index.html" (
    echo [1/2] 首次运行，正在构建前端静态资源...
    pushd frontend
    if not exist "node_modules" call npm install --no-audit --no-fund
    call npm run build
    if errorlevel 1 (
        echo [错误] 前端构建失败，请检查 Node.js 环境。
        popd
        pause
        exit /b 1
    )
    popd
) else (
    echo [1/2] 前端静态资源已就绪。
)

echo [2/2] 正在启动后端服务（http://127.0.0.1:5000）...
echo 演示账号: admin / admin123 ^| handler1 / handler123 ^| user1 / user123
start "" http://127.0.0.1:5000
cd backend
python run.py
pause
