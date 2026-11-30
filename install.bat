@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo  家教信息平台 · 一键安装依赖
echo ============================================
if not exist venv (
    echo 创建虚拟环境...
    python -m venv venv
)
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
echo.
echo 依赖安装完成。下一步：
echo   1) 启动 phpStudy 的 MySQL，并执行  python scripts\init_db.py  建表
echo   2) 执行  python scripts\seed_demo.py  写入演示数据
echo   3) 双击 启动.bat 运行项目
pause
