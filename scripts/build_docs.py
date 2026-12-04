"""把 docs/ 下的 Markdown 报告导出为 docx（可选再导出 PDF）。

- 支持标题 / 段落 / 列表 / 表格 / 代码块 / 引用 / 水平线；
- ```mermaid 代码块会调用 mermaid.ink 渲染成图片插入（渲染结果缓存在 docs/导出/mermaid/）；
- 生成后可用本机 Word 另存为 PDF（需要 pywin32 + Microsoft Word）。

用法：
    python scripts/build_docs.py            # 生成 docx
    python scripts/build_docs.py --pdf      # 生成 docx 并转 PDF
"""
import base64
import hashlib
import os
import re
import sys

import requests
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "docs", "导出")
MERMAID_DIR = os.path.join(OUT_DIR, "mermaid")

JOBS = [
    ("docs/数据库/实验报告.md", "数据库大作业-实验报告.docx"),
    ("docs/数据库/需求文档.md", "数据库大作业-需求文档.docx"),
    ("docs/数据库/设计文档.md", "数据库大作业-设计文档.docx"),
    ("docs/数据库/数据字典.md", "数据库大作业-数据字典.docx"),
    ("docs/数据库/测试用例.md", "数据库大作业-测试用例.docx"),
    ("docs/软工/实验报告-16章.md", "软件工程大作业-16章报告.docx"),
    ("docs/软工/UML图.md", "软件工程大作业-UML三图.docx"),
    ("docs/数据库/PPT大纲.md", "数据库大作业-PPT提纲（14张）.docx"),
    ("docs/说明文档-板块与作业要求对应.md", "说明文档-板块与作业要求对应.docx"),
]


# ---------- 基础工具 ----------
def set_cn_font(run, name="宋体", size=None, bold=None, color=None):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if color is not None:
        run.font.color.rgb = RGBColor(*color)


def shade(cell_or_para, hex_color):
    el = OxmlElement("w:shd")
    el.set(qn("w:val"), "clear")
    el.set(qn("w:color"), "auto")
    el.set(qn("w:fill"), hex_color)
    if hasattr(cell_or_para, "_tc"):
        cell_or_para._tc.get_or_add_tcPr().append(el)
    else:
        cell_or_para._p.get_or_add_pPr().append(el)


INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\))")


def add_inline(paragraph, text, size=11, base_font="宋体", color=None):
    """解析 **粗体**、`代码`、[文字](链接)。"""
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            set_cn_font(run, base_font, size, bold=True, color=color)
        elif part.startswith("`") and part.endswith("`"):
            run = paragraph.add_run(part[1:-1])
            set_cn_font(run, "Consolas", size - 0.5)
            run.font.color.rgb = RGBColor(0xC0, 0x39, 0x2B)
        elif part.startswith("[") and "](" in part:
            m = re.match(r"\[([^\]]+)\]\(([^)]+)\)", part)
            run = paragraph.add_run(m.group(1) if m else part)
            set_cn_font(run, base_font, size, color=color)
            if m and m.group(2).startswith("http"):
                run2 = paragraph.add_run(f"（{m.group(2)}）")
                set_cn_font(run2, base_font, size - 1, color=(0x66, 0x66, 0x66))
        else:
            run = paragraph.add_run(part)
            set_cn_font(run, base_font, size, color=color)


def strip_md(text):
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return text


# ---------- Mermaid ----------
def render_mermaid(code, idx):
    os.makedirs(MERMAID_DIR, exist_ok=True)
    h = hashlib.md5(code.encode("utf-8")).hexdigest()[:12]
    path = os.path.join(MERMAID_DIR, f"mermaid_{idx:02d}_{h}.jpg")
    if os.path.exists(path):
        return path
    enc = base64.urlsafe_b64encode(code.encode("utf-8")).decode("ascii")
    url = "https://mermaid.ink/img/" + enc
    try:
        r = requests.get(url, timeout=90)
        r.raise_for_status()
        with open(path, "wb") as f:
            f.write(r.content)
        return path
    except Exception as e:  # 网络失败时降级：不插图，正文保留源码说明
        print(f"  ! mermaid 渲染失败：{e}")
        return None


# ---------- Markdown 解析 ----------
TABLE_SEP = re.compile(r"^\|?[\s:-]+\|[\s:|-]*$")


def is_table_sep(line):
    return bool(TABLE_SEP.match(line.strip())) and "-" in line


def split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def setup_document():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.54)
    sec.bottom_margin = Cm(2.54)
    sec.left_margin = Cm(2.6)
    sec.right_margin = Cm(2.6)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    normal.paragraph_format.line_spacing = 1.4
    normal.paragraph_format.space_after = Pt(4)
    return doc


def heading(doc, level, text):
    sizes = {1: 18, 2: 15, 3: 13, 4: 12, 5: 11.5, 6: 11}
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12 if level <= 2 else 8)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    if level == 1:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(strip_md(text))
    set_cn_font(run, "黑体", sizes.get(level, 11), bold=True)
    return p


def code_block(doc, lines):
    for line in lines:
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.6)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        shade(p, "F2F2F2")
        run = p.add_run(line if line else " ")
        set_cn_font(run, "Consolas", 8.5)


def table(doc, rows):
    ncol = max(len(r) for r in rows)
    t = doc.add_table(rows=len(rows), cols=ncol)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate(rows):
        for j in range(ncol):
            cell = t.cell(i, j)
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            val = row[j] if j < len(row) else ""
            run = p.add_run(strip_md(val))
            set_cn_font(run, "宋体", 9.5, bold=(i == 0))
            if i == 0:
                shade(cell, "D9E2F3")
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def convert(md_path, docx_name):
    with open(md_path, encoding="utf-8") as f:
        lines = f.read().splitlines()

    doc = setup_document()
    i = 0
    mermaid_no = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # 代码块
        if stripped.startswith("```"):
            lang = stripped[3:].strip().lower()
            i += 1
            buf = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1  # 跳过结束 ```
            if lang == "mermaid":
                mermaid_no += 1
                img = render_mermaid("\n".join(buf), mermaid_no)
                if img:
                    p = doc.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.add_run().add_picture(img, width=Inches(5.6))
                    cap = doc.add_paragraph()
                    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    r = cap.add_run(f"图 {mermaid_no} · Mermaid 渲染")
                    set_cn_font(r, "楷体", 9, color=(0x80, 0x80, 0x80))
                else:
                    code_block(doc, buf)
            else:
                code_block(doc, buf)
            continue

        # 表格
        if stripped.startswith("|") and i + 1 < len(lines) and is_table_sep(lines[i + 1]):
            rows = [split_row(line)]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            table(doc, rows)
            continue

        # 标题
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            heading(doc, len(m.group(1)), m.group(2))
            i += 1
            continue

        # 水平线
        if re.match(r"^(-{3,}|\*{3,})$", stripped):
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(6)
            pPr = p._p.get_or_add_pPr()
            pbdr = OxmlElement("w:pBdr")
            bottom = OxmlElement("w:bottom")
            bottom.set(qn("w:val"), "single")
            bottom.set(qn("w:sz"), "6")
            bottom.set(qn("w:color"), "BFBFBF")
            pbdr.append(bottom)
            pPr.append(pbdr)
            i += 1
            continue

        # 引用
        if stripped.startswith(">"):
            text = re.sub(r"^>\s?", "", stripped)
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.8)
            p.paragraph_format.space_after = Pt(4)
            add_inline(p, text, size=10, color=(0x59, 0x59, 0x59))
            i += 1
            continue

        # 列表
        m = re.match(r"^(\s*)[-*+]\s+(.*)$", line)
        if m:
            indent = len(m.group(1)) // 2
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.left_indent = Cm(0.74 + 0.6 * indent)
            p.paragraph_format.space_after = Pt(2)
            add_inline(p, m.group(2))
            i += 1
            continue

        m = re.match(r"^(\s*)(\d+)\.\s+(.*)$", line)
        if m:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.74 + 0.6 * (len(m.group(1)) // 2))
            p.paragraph_format.first_line_indent = Cm(-0.5)
            p.paragraph_format.space_after = Pt(2)
            add_inline(p, f"{m.group(2)}. {m.group(3)}")
            i += 1
            continue

        # 空行
        if not stripped:
            i += 1
            continue

        # 普通段落
        p = doc.add_paragraph()
        add_inline(p, stripped)
        i += 1

    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, docx_name)
    doc.save(out_path)
    print("  ->", os.path.relpath(out_path, ROOT))
    return out_path


def to_pdf(docx_paths):
    try:
        import win32com.client as win32
    except ImportError:
        print("! 未安装 pywin32，跳过 PDF 导出（可 pip install pywin32）")
        return

    word = win32.Dispatch("Word.Application")
    word.Visible = False
    try:
        for path in docx_paths:
            abs_path = os.path.abspath(path)
            pdf_path = os.path.splitext(abs_path)[0] + ".pdf"
            doc = word.Documents.Open(abs_path)
            try:
                doc.SaveAs(pdf_path, FileFormat=17)  # wdFormatPDF
            finally:
                doc.Close(False)
            print("  -> PDF", os.path.relpath(pdf_path, ROOT))
    finally:
        word.Quit()


def main():
    want_pdf = "--pdf" in sys.argv
    os.makedirs(OUT_DIR, exist_ok=True)
    made = []
    for md, name in JOBS:
        src = os.path.join(ROOT, md)
        if not os.path.exists(src):
            print("! 跳过（不存在）：", md)
            continue
        print("转换：", md)
        made.append(convert(src, name))
    if want_pdf:
        to_pdf(made)
    print("完成，输出目录：", OUT_DIR)


if __name__ == "__main__":
    main()
