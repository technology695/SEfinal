"""智能体相关接口。

- POST /api/agent/parse      自然语言 → 结构化需求字段
- POST /api/agent/match      需求单 → 教员推荐（Top-N + 推荐理由，写 match_logs）
- POST /api/agent/assistant  统一智能助手：找老师 / 找学生 / 咨询
"""
import openai
from flask import Blueprint, jsonify, request

from app.agent import assistant as assistant_agent
from app.agent import logs
from app.agent import matcher as matcher_agent
from app.agent import parser as parser_agent
from app.agent import runtime as ai_runtime
from app.models import TeacherProfile, TutorOrder, User

bp = Blueprint("agent", __name__, url_prefix="/api/agent")

_AI_DOWN_ERRORS = (ai_runtime.AINotReady, openai.APIConnectionError, openai.APITimeoutError)


def _ai_down(exc):
    """AI 运行时不可用：返回 503 + 状态快照，前端据此渲染「一键安装」卡片。"""
    message = str(exc) or "AI 服务不可用"
    if isinstance(exc, (openai.APIConnectionError, openai.APITimeoutError)):
        message = "无法连接本地 AI 服务（Ollama），请点击下方「安装 AI 组件」或稍后重试。"
    return jsonify({"ok": False, "error": message, "ai_status": ai_runtime.snapshot()}), 503


@bp.get("/runtime/status")
def runtime_status():
    return jsonify(ai_runtime.snapshot())


@bp.post("/runtime/provision")
def runtime_provision():
    started = ai_runtime.provision()
    return jsonify({"ok": True, "started": started, "state": ai_runtime.snapshot()})


@bp.post("/parse")
def parse():
    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    if not text:
        return jsonify({"ok": False, "error": "请填写需求描述"}), 400

    try:
        requirement, hit = parser_agent.parse_requirement(text)
    except _AI_DOWN_ERRORS as exc:
        return _ai_down(exc)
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
    try:
        recommendations, hit = matcher_agent.recommend(requirement, teachers, top_n=3)
    except _AI_DOWN_ERRORS as exc:
        return _ai_down(exc)

    # 补充展示字段（姓名/学校/工号等），供前端渲染成可读卡片
    tids = [r["teacher_id"] for r in recommendations]
    profs = {p.user_id: p for p in TeacherProfile.query.filter(TeacherProfile.user_id.in_(tids)).all()} if tids else {}
    users = {u.id: u for u in User.query.filter(User.id.in_(tids)).all()} if tids else {}
    for r in recommendations:
        p = profs.get(r["teacher_id"])
        uu = users.get(r["teacher_id"])
        r["real_name"] = p.real_name if p else ""
        r["nickname"] = uu.nickname if uu else ""
        r["gender"] = p.gender if p else ""
        r["school"] = p.school if p else ""
        r["major"] = p.major if p else ""
        r["degree"] = p.degree if p else ""
        r["employee_no"] = p.employee_no if p else ""
        r["experience_years"] = p.experience_years if p else 0
        r["region"] = p.region if p else ""
        r["rating"] = float(p.rating if p else 5.0)
        r["rating_count"] = p.rating_count if p else 0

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
    try:
        return jsonify(assistant_agent.assistant.run(text))
    except _AI_DOWN_ERRORS as exc:
        return _ai_down(exc)
