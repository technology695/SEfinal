@echo off
chcp 65001 >nul
echo ============================================
echo  配置 Ollama：模型目录指向 D 盘 + 导入 Qwen2.5-1.5B
echo ============================================
echo.

rem 1) 模型目录指向 D 盘（setx 对新终端生效；set 对当前终端生效）
setx OLLAMA_MODELS "D:\ollama\models" >nul
set "OLLAMA_MODELS=D:\ollama\models"
echo [1/3] 模型目录已指向 D:\ollama\models

rem 2) 下载 GGUF（阿里魔搭国内 CDN，绕开慢的 ollama 官方仓库）
set "GGUF_DIR=D:\ollama\gguf"
set "GGUF_FILE=%GGUF_DIR%\qwen2.5-1.5b-instruct-q4_k_m.gguf"
if not exist "%GGUF_FILE%" (
    echo [2/3] 正在下载模型文件（约 1.1GB，支持断点续传）...
    if not exist "%GGUF_DIR%" mkdir "%GGUF_DIR%"
    curl -L --retry 5 --retry-delay 5 -C - -o "%GGUF_FILE%" "https://www.modelscope.cn/models/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/master/qwen2.5-1.5b-instruct-q4_k_m.gguf"
    if errorlevel 1 (
        echo 下载失败，请检查网络后重新运行（会自动续传）。
        pause
        exit /b 1
    )
) else (
    echo [2/3] 模型文件已存在，跳过下载。
)

rem 3) 导入为 ollama 模型
echo [3/3] 正在导入为模型 qwen2.5:1.5b ...
ollama create qwen2.5:1.5b -f "%~dp0qwen2.5-1.5b.Modelfile"
if errorlevel 1 (
    echo 导入失败：请确认已安装 Ollama，并「重新打开终端」后再运行本脚本。
    pause
    exit /b 1
)

echo.
echo 完成！模型 qwen2.5:1.5b 已就绪，可用 ollama list 查看。
pause
