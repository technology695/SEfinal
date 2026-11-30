@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist venv\Scripts\activate.bat (
    echo 未找到虚拟环境，请先运行 install.bat
    pause
    exit /b 1
)
call venv\Scripts\activate.bat
python run.py
pause
