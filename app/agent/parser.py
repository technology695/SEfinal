"""需求解析智能体：把家长的自然语言描述解析成结构化的家教需求字段。

面向对象设计：ParserAgent 显式拆出 感知(perceive) → 决策(decide) → 执行(execute)，
这是软工课「大模型型」智能体的核心：自然语言 → 结构化数据。
"""
import json

from app import constants
from app.agent.llm_client import cached_llm_json

SYSTEM = "你是一个家教信息平台的需求解析助手。请只输出 JSON，不要输出任何多余文字。"


class ParserAgent:
    """需求解析智能体。感知=收自然语言；决策=LLM 抽取字段；执行=白名单校验+序列化。"""

    def perceive(self, text):
        """感知：接收并清洗家长输入。"""
        return (text or "").strip()

    def decide(self, text):
        """决策：调用本地大模型，把自然语言解析成 JSON。返回 (data, cache_hit)。"""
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

需求描述：
{text}

只输出 JSON 对象。"""
        return cached_llm_json(prompt, system=SYSTEM)

    def execute(self, data):
        """执行：白名单兜底校验，把 LLM 输出规整成可落库的结构。"""
        if not isinstance(data, dict):
            return None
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
        text = self.perceive(text)
        if not text:
            return None, False
        data, hit = self.decide(text)
        return self.execute(data), hit


# 单例（供路由复用）
parser = ParserAgent()


def parse_requirement(text):
    """兼容旧调用的模块级入口。"""
    return parser.run(text)
