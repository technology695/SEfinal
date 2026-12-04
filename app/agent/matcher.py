"""匹配推荐智能体：家长找老师 —— 给定结构化需求 + 候选教员，用 LLM 打分排序并生成理由。

感知=读取需求与教员档案；决策=规则粗筛(学科/年级) + LLM 精排；执行=规整结果。
"""
import json

from app.agent.llm_client import cached_llm_json

SYSTEM = "你是一个家教匹配助手。请只输出 JSON，不要输出任何多余文字。"


class MatcherAgent:
    """家长找老师匹配智能体。"""

    def perceive(self, teachers):
        """感知：读取候选教员，产出精简档案。"""
        return [self._brief(t) for t in teachers]

    def decide(self, requirement, teachers, top_n):
        """决策：先规则粗筛，再 LLM 精排打分。"""
        candidates = [t for t in teachers if self.coarse_ok(requirement, t)] or teachers
        briefs = [self._brief(t) for t in candidates]
        prompt = f"""请根据以下需求，从候选教员中选出最合适的 {top_n} 位，按匹配度从高到低排序。
请优先满足：学科、年级、区域、老师性别（teacher_gender）、院校、教龄经验、时薪预算。

需求：{json.dumps(requirement, ensure_ascii=False)}

候选教员：{json.dumps(briefs, ensure_ascii=False)}

输出 JSON 数组，每项字段：
- teacher_id: 教员编号（沿用候选里的值）
- score: 0~100 的匹配分
- reason: 一句话推荐理由

只输出 JSON 数组。"""
        data, hit = cached_llm_json(prompt, system=SYSTEM)
        return data, hit

    def execute(self, data, top_n):
        """执行：规整 LLM 输出为 [{teacher_id, score, reason}]，并按 teacher_id 去重。"""
        if not isinstance(data, list):
            return []
        result, seen = [], set()
        for item in data:
            if isinstance(item, dict) and item.get("teacher_id") is not None:
                tid = item["teacher_id"]
                if tid in seen:
                    continue
                seen.add(tid)
                result.append({
                    "teacher_id": tid,
                    "score": item.get("score", 0),
                    "reason": item.get("reason", ""),
                })
        return result[:top_n]

    def run(self, requirement, teachers, top_n=3):
        """感知 → 决策 → 执行。返回 (推荐列表, 是否命中缓存)。"""
        data, hit = self.decide(requirement, teachers, top_n)
        recs = self.execute(data, top_n)
        return self._rule_adjust(requirement, teachers, recs), hit

    def _rule_adjust(self, requirement, teachers, recs):
        """规则兜底：对关键硬约束（老师性别）做确定性加分并重排，弥补小模型排序偏差。"""
        want_gender = (requirement.get("teacher_gender") or "").strip()
        if want_gender not in ("男", "女"):
            return recs
        tmap = {t.user_id: t for t in teachers}
        for r in recs:
            t = tmap.get(r["teacher_id"])
            if t and t.gender == want_gender:
                r["score"] = round(float(r["score"]) + 15, 1)
                if "性别" not in (r.get("reason") or ""):
                    r["reason"] = "符合性别要求（" + want_gender + "）· " + (r.get("reason") or "")
        recs.sort(key=lambda x: float(x["score"]), reverse=True)
        return recs

    @staticmethod
    def coarse_ok(requirement, t):
        """规则粗筛：学科 + 年级必须匹配。"""
        subs = t.teach_subjects or []
        grades = t.teach_grades or []
        return (requirement.get("subject") in subs) and (requirement.get("grade") in grades)

    @staticmethod
    def _brief(t):
        return {
            "teacher_id": t.user_id,
            "real_name": t.real_name or "",
            "gender": t.gender or "不限",
            "school": t.school or "",
            "major": t.major or "",
            "degree": t.degree or "",
            "teach_grades": t.teach_grades or [],
            "teach_subjects": t.teach_subjects or [],
            "region": t.region or "",
            "expected_rate": float(t.expected_rate or 0),
            "experience_years": t.experience_years or 0,
            "rating": float(t.rating or 5.0),
            "rating_count": t.rating_count or 0,
            "intro": (t.intro or "")[:200],
        }


# 单例
matcher = MatcherAgent()


def recommend(requirement, teachers, top_n=3):
    """兼容旧调用的模块级入口。"""
    return matcher.run(requirement, teachers, top_n)
