"""智能助手：统一入口，按意图路由到 找老师 / 找学生 / 咨询 三个智能体。

感知 = 意图识别 + 实体抽取；决策 = 规则粗筛 + LLM 精排/生成；执行 = 结果落库 + 回传。
"""
from flask import current_app

from app import constants
from app.agent import advisor as advisor_module
from app.agent import logs
from app.agent import matcher as matcher_module
from app.agent import order_matcher as order_matcher_module
from app.agent import parser as parser_module
from app.models import TeacherProfile, TutorOrder


class AssistantAgent:
    """统一智能助手：意图路由 + 编排 + 决策留痕。"""

    def perceive(self, text):
        """感知：识别用户意图（咨询 / 找学生 / 找老师）。"""
        text = (text or "").strip()
        # 咨询类：疑问/请教语气优先，避免「家教要注意什么」被误判成找老师
        if any(k in text for k in ("注意", "技巧", "如何", "怎么", "什么", "怎么样", "流程", "备课", "沟通", "试讲", "建议")):
            return "chat", text
        if any(k in text for k in ("找学生", "的学生", "生源", "接单", "找单", "招学生", "带学生", "我教", "我是老师", "我是教员")):
            return "match_order", text
        if any(k in text for k in ("老师", "教员", "辅导", "补课", "家教", "授课", "助教")):
            return "match_teacher", text
        return "chat", text

    def decide(self, intent, text):
        """决策：按意图调用对应智能体，返回未落库的中间结果。"""
        if intent == "match_teacher":
            requirement, hit = parser_module.parser.run(text)
            if requirement is None:
                return None
            teachers = self._query_teachers()
            recs, hit2 = matcher_module.matcher.run(requirement, teachers, top_n=3)
            return {"intent": intent, "requirement": requirement, "recommendations": recs,
                    "teachers": teachers, "cache_hit": hit or hit2}
        if intent == "match_order":
            requirement, hit = parser_module.parser.run(text)
            if requirement is None:
                return None
            orders = self._query_orders()
            recs, hit2 = order_matcher_module.order_matcher.run(requirement, orders, top_n=3)
            return {"intent": intent, "requirement": requirement, "recommendations": recs,
                    "orders": orders, "cache_hit": hit or hit2}
        answer, hit = advisor_module.advisor.run(text)
        return {"intent": "chat", "answer": answer, "cache_hit": hit}

    def execute(self, decision):
        """执行：把每条推荐落库（match_logs）+ 补全展示字段。"""
        if decision is None:
            return {"ok": False, "error": "没听懂，请换一种说法（例如加上年级、学科、区域）。"}
        model = current_app.config.get("LLM_MODEL", "")

        if decision["intent"] == "match_teacher":
            req = decision["requirement"]
            tmap = {t.user_id: t for t in decision["teachers"]}
            items = []
            for r in decision["recommendations"]:
                branches = {
                    "intent": "match_teacher",
                    "extracted": req,
                    "coarse_filter": ["学科", "年级"],
                    "cache_hit": decision["cache_hit"],
                    "model": model,
                }
                logs.log_match(None, r["teacher_id"], r["score"], r["reason"], branches)
                items.append(self._teacher_card(r, tmap.get(r["teacher_id"])))
            return {"ok": True, "intent": "match_teacher", "requirement": req, "recommendations": items}

        if decision["intent"] == "match_order":
            req = decision["requirement"]
            omap = {o.id: o for o in decision["orders"]}
            items = []
            for r in decision["recommendations"]:
                branches = {
                    "intent": "match_order",
                    "extracted": req,
                    "coarse_filter": ["学科", "年级"],
                    "cache_hit": decision["cache_hit"],
                    "model": model,
                }
                logs.log_match(r["order_id"], None, r["score"], r["reason"], branches)
                items.append(self._order_card(r, omap.get(r["order_id"])))
            return {"ok": True, "intent": "match_order", "requirement": req, "recommendations": items}

        return {"ok": True, "intent": "chat", "answer": decision["answer"], "cache_hit": decision["cache_hit"]}

    def run(self, text):
        """感知 → 决策 → 执行。"""
        intent, text = self.perceive(text)
        if not text:
            return {"ok": False, "error": "请输入内容"}
        decision = self.decide(intent, text)
        return self.execute(decision)

    # ---- 内部查询与卡片 ----
    @staticmethod
    def _query_teachers():
        return TeacherProfile.query.all()

    @staticmethod
    def _query_orders():
        return (
            TutorOrder.query.filter_by(is_deleted=0, status=constants.ORDER_PUBLISHED)
            .order_by(TutorOrder.id.desc())
            .all()
        )

    @staticmethod
    def _teacher_card(r, t):
        card = dict(r)
        if t:
            card.update({
                "name": t.real_name or "",
                "gender": t.gender or "不限",
                "school": t.school or "",
                "major": t.major or "",
                "degree": t.degree or "",
                "subjects": t.teach_subjects or [],
                "grades": t.teach_grades or [],
                "region": t.region or "",
                "rate": float(t.expected_rate or 0),
                "experience_years": t.experience_years or 0,
                "rating": float(t.rating or 5.0),
                "rating_count": t.rating_count or 0,
                "employee_no": t.employee_no or "",
            })
        return card

    @staticmethod
    def _order_card(r, o):
        card = dict(r)
        if o:
            card.update({
                "full_no": o.full_no or o.order_no,
                "grade": o.grade,
                "subject": o.subject,
                "location": o.location or "",
                "student_gender": o.student_gender or "不限",
                "hourly_rate": o.hourly_rate or "",
                "student_info": o.student_info or "",
            })
        return card


# 单例
assistant = AssistantAgent()
