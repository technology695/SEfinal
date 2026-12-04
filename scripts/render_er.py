"""把 docs/数据库/ER图.md 里的 Mermaid erDiagram 渲染成 PNG。

输出：docs/数据库/ER图.png（可直接插入数据库课 PPT 第 7 张）

用法：
    python scripts/render_er.py
"""
import base64
import os
import re
import sys
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MD = os.path.join(ROOT, "docs", "数据库", "ER图.md")
OUT = os.path.join(ROOT, "docs", "数据库", "ER图.png")


def extract_mermaid(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"```mermaid\n(.*?)```", text, re.S)
    if not m:
        raise SystemExit("ER图.md 中没有找到 mermaid 代码块")
    return m.group(1).strip()


def render(code, tries=5):
    enc = base64.urlsafe_b64encode(code.encode("utf-8")).decode("ascii")
    url = "https://mermaid.ink/img/" + enc + "?type=png&bgColor=FFFFFF"
    for i in range(1, tries + 1):
        try:
            r = requests.get(url, timeout=120)
            if r.status_code == 200 and r.content[:8] == b"\x89PNG\r\n\x1a\n":
                return r.content
            print(f"  第 {i} 次失败：HTTP {r.status_code}")
        except Exception as e:
            print(f"  第 {i} 次失败：{e}")
        time.sleep(2 * i)
    return None


def main():
    code = extract_mermaid(MD)
    png = render(code)
    if not png:
        sys.exit("渲染失败，请检查网络或把源码贴到 https://mermaid.live 手动导出")
    with open(OUT, "wb") as f:
        f.write(png)
    print("渲染成功：", os.path.relpath(OUT, ROOT), f"（{len(png) // 1024} KB）")


if __name__ == "__main__":
    main()
