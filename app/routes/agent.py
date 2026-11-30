"""智能体相关接口。

- POST /api/agent/parse      自然语言 → 结构化需求字段
- POST /api/agent/match      需求单 → 教员推荐（Top-N + 推荐理由，写 match_logs）
- POST /api/agent/assistant  统一智能助手：找老师 / 找学生 / 咨询
"""
from flask import Blueprint, jsonify, request

from app.agent import assistant as assistant_agent
from app.agent import logs
from app.agent import matcher as matcher_agent
from app.agent import parser as parser_agent
from app.models import TeacherProfile, TutorOrder

bp = Blueprint("agent", __name__, url_prefix="/api/agent")


@bp.post("/parse")
def parse():
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    if not text:
        return jsonify({"ok": False, "error": "请填写需求描述"}), 400

    requirement, hit = parser_agent.parse_requirement(text)
    if requirement is None:
        return jsonify({"ok": False, "error": "解析失败，请重试"}), 502

    return jsonify({"ok": True, "requirement": requirement, "cache_hit": hit})


@bp.post("/match")
def match():
    data = request.get_json(silent=True) or {}
    order_id = data.get("order_id")

    if order_id:
        order = TutorOrder.query.get(order_id)
        if not order:
            return jsonify({"ok": False, "error": "需求单不存在"}), 404
        requirement = {
            "grade": order.grade,
            "subject": order.subject,
            "location": order.location,
            "student_gender": order.student_gender,
            "hourly_rate": order.hourly_rate,
            "textbook_version": order.textbook_version,
            "student_info": order.student_info,
            "teacher_requirement": order.teacher_requirement,
        }
    else:
        requirement = data.get("requirement")
        if not isinstance(requirement, dict):
            return jsonify({"ok": False, "error": "缺少 requirement"}), 400

    teachers = TeacherProfile.query.all()
    recommendations, hit = matcher_agent.recommend(requirement, teachers, top_n=3)

    # 决策留痕：每条推荐写 match_logs，branches 记录决策路径
    for r in recommendations:
        logs.log_match(
            order_id or None,
            r["teacher_id"],
            r["score"],
            r["reason"],
            {"intent": "match_teacher", "extracted": requirement,
             "coarse_filter": ["学科", "年级"], "cache_hit": hit},
        )

    return jsonify({"ok": True, "recommendations": recommendations, "cache_hit": hit})


@bp.post("/assistant")
def assistant():
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    return jsonify(assistant_agent.assistant.run(text))
