"""工单业务逻辑。由路由统一提交事务，确保日志与工单同时写入。"""

import json

from ..common import ApiError
from ..extensions import db
from ..models import TicketLog, now
from .llm_service import analyze_ticket

TRANSITIONS = {
    "assign": (("pending",), "assigned"),
    "start": (("assigned",), "processing"),
    "resolve": (("processing",), "resolved"),
    "close": (("resolved",), "closed"),
    "reject": (("pending", "assigned", "processing"), "rejected"),
    "reopen": (("resolved", "closed", "rejected"), "pending"),
}


def log_action(ticket, operator, action, previous, comment, at):
    db.session.add(TicketLog(
        ticket_id=ticket.id, action=action, from_status=previous, to_status=ticket.status,
        operator_id=operator.id, operator_name=operator.real_name, comment=comment, created_at=at,
    ))
    ticket.updated_at = at


def record_creation(ticket, operator):
    ticket.creator = operator
    db.session.add(ticket)
    db.session.flush()
    log_action(ticket, operator, "create", None, "提交工单", ticket.created_at)


def apply_analysis(ticket, operator, config=None, at=None):
    result = analyze_ticket(ticket.title, ticket.content, ticket.feedback_type, config)
    for key in ("category", "sentiment", "sentiment_score", "priority", "analysis_source"):
        setattr(ticket, key, result[key])
    ticket.ai_summary = result["summary"]
    ticket.ai_keywords = json.dumps(result["keywords"], ensure_ascii=False)
    ticket.ai_suggested_reply = result["suggested_reply"]
    source = "大模型" if ticket.analysis_source == "llm" else "本地规则"
    log_action(ticket, operator, "analyze", ticket.status, f"{source}分析完成", at or now())


def transition(ticket, action, operator, *, assignee=None, comment="", resolution_note="", at=None):
    if action not in TRANSITIONS:
        raise ApiError("未知的流转操作")
    valid_from, target = TRANSITIONS[action]
    previous = ticket.status
    if previous not in valid_from:
        raise ApiError(f"当前状态 {previous} 不允许执行 {action}", 409)
    if operator.role not in ("admin", "handler"):
        raise ApiError("无权流转工单", 403)
    if (operator.role == "handler" and action in ("start", "resolve", "reject")
            and ticket.assignee_id and ticket.assignee_id != operator.id):
        raise ApiError("仅当前处理人或管理员可执行此操作", 403)

    at = at or now()
    if action == "assign":
        if not assignee or not assignee.is_active or assignee.role != "handler":
            raise ApiError("请选择有效且在职的处理人员")
        ticket.assignee = assignee
        comment = f"分派给{assignee.real_name}" + (f"，{comment}" if comment else "")
    elif action == "resolve":
        if not (resolution_note or comment):
            raise ApiError("请填写处理结果")
        ticket.resolution_note = resolution_note or comment
        ticket.resolved_at = at
        if resolution_note and comment:
            comment = f"{resolution_note}（{comment}）"
        else:
            comment = ticket.resolution_note
    elif action == "close":
        ticket.closed_at = at
    elif action == "reject":
        if not comment:
            raise ApiError("请填写驳回原因")
        ticket.resolution_note = comment
    elif action == "reopen":
        ticket.assignee = None
        ticket.resolution_note = ""
        ticket.closed_at = ticket.resolved_at = None

    ticket.status = target
    log_action(ticket, operator, action, previous, comment, at)
