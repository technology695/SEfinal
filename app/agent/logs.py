"""智能体匹配日志落库：决策留痕，供软工报告「决策正确性验证」使用。"""
from app.extensions import db
from app.models import MatchLog


def log_match(tutor_order_id, teacher_id, score, reason, branches):
    """把一条推荐结果写入 match_logs。

    branches（JSON）记录决策路径：意图、抽取结果、粗筛规则、缓存命中、模型名等，
    让每次「感知→决策→执行」都可追溯、可验证。
    """
    db.session.add(MatchLog(
        tutor_order_id=tutor_order_id,
        teacher_id=teacher_id,
        score=score,
        reason=reason,
        branches=branches,
    ))
    db.session.commit()
