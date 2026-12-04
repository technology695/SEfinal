"""需求解析智能体：把家长的自然语言描述解析成结构化的家教需求字段。

面向对象设计：ParserAgent 显式拆出 感知(perceive) → 决策(decide) → 执行(execute)，
这是软工课「大模型型」智能体的核心：自然语言 → 结构化数据。

- 感知(perceive)：接收并清洗家长输入，用规则做初步抽取（学科/老师性别关键词），形成规则提示；
- 决策(decide)：把「文本 + 规则提示」交给本地大模型，抽取并推断最终结构化字段；
- 执行(execute)：对结果做白名单校验 + 规则兜底 + 默认值/类型规整，输出可落库结构。
"""
import json

from app import constants
from app.agent.llm_client import cached_llm_json

SYSTEM = "你是一个家教信息平台的需求解析助手。请只输出 JSON，不要输出任何多余文字。"


class ParserAgent:
    """需求解析智能体。感知=规则抽取+清洗；决策=LLM 抽取；执行=白名单校验+规整。"""

    # 感知阶段用的规则关键词：学科
    SUBJECT_HINTS = {
        "数学": ["数学"],
        "英语": ["英语", "英文"],
        "语文": ["语文", "阅读", "写作"],
        "物理": ["物理"],
        "化学": ["化学"],
        "生物": ["生物"],
        "历史": ["历史"],
        "政治": ["政治"],
        "地理": ["地理"],
        "体育": ["体育"],
        "音乐": ["音乐", "钢琴", "声乐"],
        "美术": ["美术", "画画"],
        "艺术": ["艺术"],
    }

    def perceive(self, text):
        """感知：接收并清洗家长输入，用规则做初步抽取（不依赖大模型）。"""
        text = (text or "").strip()
        hints = {"subject": None, "gender": None}
        for subj, kws in self.SUBJECT_HINTS.items():
            if any(k in text for k in kws):
                hints["subject"] = subj
                break
        if "女老师" in text or "女教员" in text:
            hints["gender"] = "女"
        elif "男老师" in text or "男教员" in text:
            hints["gender"] = "男"
        return {"text": text, "hints": hints}

    def decide(self, perceived):
        """决策：把感知结果（文本 + 规则提示）交给本地大模型，抽取并推断最终字段。"""
        text = perceived["text"]
        hints = perceived["hints"]
        prompt = f"""请把下面的家长需求描述解析成 JSON 对象，字段如下：
- grade: 年级，只能是 {"、".join(constants.GRADES)} 之一（推断不出填 "小学"）
- subject: 学科，只能是 {"、".join(constants.SUBJECTS)} 之一
- location: 上课地点（尽量精确到地铁站，缺失则空字符串）
- student_gender: 学生性别，只能是 男/女/不限 之一
- hourly_rate: 时薪，数字（如 150）或范围字符串（如 "90-130"），缺失则空字符串
- textbook_version: 教材版本，缺失则空字符串
- student_info: 学生基本情况（年级、薄弱点等）
- teacher_requirement: 对教员的要求
- teacher_gender: 家长希望找的老师性别，只能是 男/女/不限 之一（"女老师"→"女"，"男老师"→"男"，未指定→"不限"）
- confidence: 0 到 1 之间的整体置信度

（规则预判可作参考：学科可能是 {hints.get("subject") or "未知"}，期望老师性别可能是 {hints.get("gender") or "不限"}）

需求描述：
{text}

只输出 JSON 对象。"""
        return cached_llm_json(prompt, system=SYSTEM)

    def execute(self, data, hints=None):
        """执行：白名单校验 + 规则兜底 + 默认值/类型规整，输出可落库结构。"""
        hints = hints or {}
        if not isinstance(data, dict):
            return None
        # 规则兜底：大模型漏抽的学科 / 老师性别，用感知阶段的规则结果补上
        if not data.get("subject") and hints.get("subject"):
            data["subject"] = hints["subject"]
        if not data.get("teacher_gender") and hints.get("gender"):
            data["teacher_gender"] = hints["gender"]
        if data.get("grade") not in constants.GRADES:
            data["grade"] = "小学"
        if data.get("subject") not in constants.SUBJECTS:
            data["subject"] = "其他"
        if data.get("student_gender") not in constants.GENDERS:
            data["student_gender"] = "不限"
        if data.get("teacher_gender") not in constants.GENDERS:
            data["teacher_gender"] = "不限"
        for key in ("location", "hourly_rate", "textbook_version", "student_info", "teacher_requirement"):
            data.setdefault(key, "")
        # 落库统一成字符串：LLM 偶发把 student_info 输出成嵌套对象
        if isinstance(data.get("student_info"), dict):
            data["student_info"] = json.dumps(data["student_info"], ensure_ascii=False)
        data.setdefault("confidence", 0.0)
        return data

    def run(self, text):
        """感知 → 决策 → 执行。返回 (结构化需求, 是否命中缓存)。解析失败 dict 为 None。"""
        perceived = self.perceive(text)
        if not perceived["text"]:
            return None, False
        data, hit = self.decide(perceived)
        return self.execute(data, perceived["hints"]), hit


# 单例（供路由复用）
parser = ParserAgent()


def parse_requirement(text):
    """兼容旧调用的模块级入口。"""
    return parser.run(text)
