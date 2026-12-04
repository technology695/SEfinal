"""生成《团队贡献量百分比表》Excel（软工大作业要求，智能体模块单独列）。

输出：docs/导出/团队贡献量表.xlsx

用法：
    python scripts/build_contribution_xlsx.py
"""
import os

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "导出", "团队贡献量表.xlsx")

MEMBERS = ["成员 A", "成员 B", "成员 C", "成员 D"]
ROLES = [
    ("组长 / 架构师", "成员 A", "总体设计、核心类与软件构架、集成"),
    ("AI 工程师", "成员 B", "智能体模块（感知-决策-执行 + LLM + 缓存）"),
    ("配置管理员 / 测试", "成员 C", "Git 仓库、一键启动、测试用例与验证"),
    ("前端 / UI", "成员 D", "页面与交互、界面设计"),
]
MODULES = [
    ("智能体模块（意图路由 + 感知-决策-执行 + LLM + 缓存 + 决策留痕）", [0.30, 0.50, 0.20, 0.00]),
    ("面向对象模型层（ORM 8 类）", [0.60, 0.20, 0.20, 0.00]),
    ("数据库设计（schema / 数据字典）", [0.50, 0.00, 0.50, 0.00]),
    ("Web 后端与路由（CRUD + 状态流转）", [0.40, 0.20, 0.40, 0.00]),
    ("前端界面与交互", [0.20, 0.10, 0.10, 0.60]),
    ("UML 建模（用例图 / 类图 / 顺序图）", [0.60, 0.20, 0.20, 0.00]),
    ("测试用例与验证", [0.30, 0.20, 0.50, 0.00]),
    ("报告文档（16 章）", [0.40, 0.30, 0.20, 0.10]),
    ("部署与 Git 发布", [0.30, 0.20, 0.50, 0.00]),
]

THIN = Side(style="thin", color="8EA9DB")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
HEAD_FILL = PatternFill("solid", fgColor="2F5597")
SUB_FILL = PatternFill("solid", fgColor="D9E2F3")
HIGHLIGHT_FILL = PatternFill("solid", fgColor="FFF2CC")
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)


def title(ws, text, ncol, subtitle=None):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncol)
    c = ws.cell(row=1, column=1, value=text)
    c.font = Font(name="微软雅黑", size=16, bold=True, color="1F3864")
    c.alignment = CENTER
    ws.row_dimensions[1].height = 32
    row = 2
    if subtitle:
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncol)
        c = ws.cell(row=2, column=1, value=subtitle)
        c.font = Font(name="微软雅黑", size=10, color="595959")
        c.alignment = LEFT
        row = 3
    return row


def header_row(ws, row, values):
    for j, v in enumerate(values, start=1):
        c = ws.cell(row=row, column=j, value=v)
        c.font = Font(name="微软雅黑", size=10.5, bold=True, color="FFFFFF")
        c.fill = HEAD_FILL
        c.alignment = CENTER
        c.border = BORDER
    ws.row_dimensions[row].height = 26


def body_row(ws, row, values, pct_cols=(), left_cols=(1,), fill=None):
    for j, v in enumerate(values, start=1):
        c = ws.cell(row=row, column=j, value=v)
        c.font = Font(name="微软雅黑", size=10)
        c.alignment = LEFT if j in left_cols else CENTER
        c.border = BORDER
        if fill:
            c.fill = fill
        if j in pct_cols and isinstance(v, str) and v.endswith("%"):
            c.number_format = "0%"
    ws.row_dimensions[row].height = 22


def sheet_roles(wb):
    ws = wb.active
    ws.title = "一、团队分工"
    row = title(
        ws,
        "团队贡献量百分比表 · 家教信息平台",
        3,
        "《软件工程》大作业提交用；成员姓名请在提交前替换为真实姓名。",
    )
    header_row(ws, row, ["角色", "成员", "主要职责"])
    row += 1
    for role, member, duty in ROLES:
        body_row(ws, row, [role, member, duty], left_cols=(3,))
        row += 1
    ws.column_dimensions["A"].width = 20
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 58


def sheet_modules(wb):
    ws = wb.create_sheet("二、模块贡献占比")
    ncol = 2 + len(MEMBERS) + 1
    row = title(
        ws,
        "模块贡献占比（智能体模块单独列）",
        ncol,
        "每行合计 100%；底部「平均贡献」为该成员在各模块中的平均占比，可作为综合贡献参考。",
    )
    header_row(ws, row, ["任务模块", *MEMBERS, "合计"])
    row += 1
    first_data = row
    for name, pcts in MODULES:
        values = [name, *[f"{p:.0%}" for p in pcts], f"{sum(pcts):.0%}"]
        is_agent = name.startswith("智能体模块")
        body_row(
            ws,
            row,
            values,
            pct_cols=range(2, ncol + 1),
            fill=HIGHLIGHT_FILL if is_agent else None,
        )
        row += 1
    last_data = row - 1

    # 平均贡献行（公式：每列平均值）
    c = ws.cell(row=row, column=1, value="平均贡献（综合参考）")
    c.font = Font(name="微软雅黑", size=10.5, bold=True)
    c.alignment = CENTER
    c.border = BORDER
    c.fill = SUB_FILL
    for j in range(2, ncol):
        col = get_column_letter(j)
        c = ws.cell(row=row, column=j, value=f"=AVERAGE({col}{first_data}:{col}{last_data})")
        c.number_format = "0.0%"
        c.font = Font(name="微软雅黑", size=10.5, bold=True)
        c.alignment = CENTER
        c.border = BORDER
        c.fill = SUB_FILL
    c = ws.cell(row=row, column=ncol, value="—")
    c.alignment = CENTER
    c.border = BORDER
    c.fill = SUB_FILL

    ws.column_dimensions["A"].width = 46
    for j in range(2, ncol + 1):
        ws.column_dimensions[get_column_letter(j)].width = 11
    ws.freeze_panes = ws.cell(row=first_data, column=2)


def sheet_notes(wb):
    ws = wb.create_sheet("三、说明")
    row = title(ws, "填写说明与评分对应", 2)
    notes = [
        ("智能体模块", "对应评分「智能体功能 + 性能」约 30%，故单独成行，便于老师核对分工。"),
        ("每行合计", "每个任务模块的成员占比之和为 100%。"),
        ("综合占比", "各成员在 9 个模块上的平均占比，用于换算个人得分权重。"),
        ("替换姓名", "「成员 A~D」请替换为真实姓名；如人数不同，增删列并保持每行合计 100%。"),
    ]
    header_row(ws, row, ["项目", "说明"])
    row += 1
    for k, v in notes:
        body_row(ws, row, [k, v], left_cols=(1, 2))
        row += 1
    ws.column_dimensions["A"].width = 16
    ws.column_dimensions["B"].width = 80


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    wb = Workbook()
    sheet_roles(wb)
    sheet_modules(wb)
    sheet_notes(wb)
    wb.save(OUT)
    print("输出：", os.path.relpath(OUT, ROOT))


if __name__ == "__main__":
    main()
