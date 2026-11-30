"""接单匹配智能体：老师找学生 —— 根据老师的授课偏好，从已发布需求单里推荐最匹配的。

与 matcher.py 对称（反向匹配），同样是 感知 → 决策 → 执行 闭环。
"""
import json

from app.agent.llm_client import cached_llm_json

SYSTEM = "你是一个家教接单助手。请只输出 JSON，不要输出任何多余文字。"


class OrderMatcherAgent:
    """老师找学生/找单匹配智能体。"""

    def decide(self, requirement, orders, top_n):
        """决策：规则粗筛(学科/年级) + LLM 精排。"""
        candidates = [o for o in orders if self.coarse_ok(requirement, o)] or orders
        briefs = [self._brief(o) for o in candidates]
        prompt = f"""请根据老师的授课偏好，从候选需求单中选出最合适的 {top_n} 单，按匹配度从高到低排序。
请优先满足：年级、学科、区域、学生性别、时薪。

老师偏好：{json.dumps(requirement, ensure_ascii=False)}

候选需求单：{json.dumps(briefs, ensure_ascii=False)}

输出 JSON 数组，每项字段：
- order_id: 需求单编号（沿用候选里的值）
- score: 0~100 的匹配分
- reason: 一句话推荐理由

只输出 JSON 数组。"""
        data, hit = cached_llm_json(prompt, system=SYSTEM)
        return data, hit

    def execute(self, data, top_n):
        """执行：规整 LLM 输出为 [{order_id, score, reason}]，并按 order_id 去重。"""
        if not isinstance(data, list):
            return []
        result, seen = [], set()
        for item in data:
            if isinstance(item, dict) and item.get("order_id") is not None:
                oid = item["order_id"]
                if oid in seen:
                    continue
                seen.add(oid)
                result.append({
                    "order_id": oid,
                    "score": item.get("score", 0),
                    "reason": item.get("reason", ""),
                })
        return result[:top_n]

    def run(self, requirement, orders, top_n=3):
        """感知 → 决策 → 执行。"""
        data, hit = self.decide(requirement, orders, top_n)
        return self.execute(data, top_n), hit

    @staticmethod
    def coarse_ok(requirement, o):
        """规则粗筛：学科 + 年级必须匹配。"""
        return (requirement.get("subject") == o.subject) and (requirement.get("grade") == o.grade)

    @staticmethod
    def _brief(o):
        return {
            "order_id": o.id,
            "full_no": o.full_no or o.order_no,
            "grade": o.grade,
            "subject": o.subject,
            "location": o.location or "",
            "student_gender": o.student_gender or "不限",
            "hourly_rate": o.hourly_rate or "",
            "student_info": (o.student_info or "")[:120],
            "teacher_requirement": (o.teacher_requirement or "")[:120],
        }


# 单例
order_matcher = OrderMatcherAgent()
