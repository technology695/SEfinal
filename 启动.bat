@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo   家教信息平台 · 一键启动
echo ============================================
echo.

rem ---- 1) 启动 MySQL（phpStudy 自带 MySQL5.7.26）----
netstat -ano | findstr ":3306" >nul 2>&1
if errorlevel 1 (
    echo [1/3] 正在启动 MySQL ...
    if exist "D:\phpstudy_pro\Extensions\MySQL5.7.26\bin\mysqld.exe" (
        start "MySQL" "D:\phpstudy_pro\Extensions\MySQL5.7.26\bin\mysqld.exe" --defaults-file="D:\phpstudy_pro\Extensions\MySQL5.7.26\my.ini" --console
        timeout /t 4 /nobreak >nul
    ) else (
        echo   未找到 mysqld.exe，请先在 phpStudy 面板安装并启动 MySQL。
    )
) else (
    echo [1/3] MySQL 已在运行。
)

rem ---- 2) 启动 Ollama ----
tasklist | findstr /i "ollama.exe" >nul 2>&1
if errorlevel 1 (
    echo [2/3] 正在启动 Ollama ...
    start "Ollama" ollama serve
    timeout /t 3 /nobreak >nul
) else (
    echo [2/3] Ollama 已在运行。
)

rem ---- 3) 确保演示账号（幂等）并启动 Flask ----
echo [3/3] 正在初始化演示账号并启动 Flask ...
if not exist venv\Scripts\activate.bat (
    echo   未找到虚拟环境，请先运行 install.bat
    pause
    exit /b 1
)
call venv\Scripts\activate.bat
python scripts\migrate_auth.py
python run.py
pause
