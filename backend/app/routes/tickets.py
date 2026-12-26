import csv
import io

from flask import Blueprint, Response, g, request
from sqlalchemy import or_, select

from ..auth import require_login
from ..common import ApiError, body, boolean, choice, integer, ok, paginate, string
from ..extensions import db
from ..models import (
    CATEGORIES, FEEDBACK_TYPES, PRIORITIES, SENTIMENTS, STATUSES,
    Ticket, User, now,
)
from ..services.llm_service import analyze_ticket
from ..services.settings import get_settings
from ..services.tickets import (
    TRANSITIONS, apply_analysis, log_action, record_creation, transition,
)

bp = Blueprint("tickets", __name__)
FILTERS = {"category": CATEGORIES, "sentiment": SENTIMENTS, "status": STATUSES,
           "priority": PRIORITIES, "feedback_type": FEEDBACK_TYPES}


def filtered_tickets():
    stmt = select(Ticket).order_by(Ticket.created_at.desc(), Ticket.id.desc())
    if g.user.role == "user":
        stmt = stmt.where(Ticket.creator_id == g.user.id)
    args = request.args
    keyword = string(args, "keyword", 150)
    if keyword:
        columns = (Ticket.title, Ticket.content, Ticket.ticket_no, Ticket.reporter_name,
                   Ticket.ai_summary, Ticket.ai_keywords)
        stmt = stmt.where(or_(*(col.contains(keyword, autoescape=True) for col in columns)))
    for key, choices in FILTERS.items():
        if args.get(key):
            stmt = stmt.where(getattr(Ticket, key) == choice(args, key, choices))
    if args.get("assignee_id"):
        stmt = stmt.where(Ticket.assignee_id == integer(args["assignee_id"], "assignee_id"))
    return stmt


def get_ticket(ticket_id):
    ticket = db.session.get(Ticket, ticket_id)
    if not ticket:
        raise ApiError("工单不存在", 404)
    if g.user.role == "user" and ticket.creator_id != g.user.id:
        raise ApiError("无权访问该工单", 403)
    return ticket


def editor_fields(data, creating=False):
    values = {}
    for key, limit in (("title", 150), ("content", 10000), ("source", 40),
                       ("reporter_name", 50), ("reporter_contact", 100)):
        required = key in ("title", "content", "source")
        if key in data or (creating and key in ("title", "content")):
            values[key] = string(data, key, limit, required=required)
    if "feedback_type" in data:
        values["feedback_type"] = choice(data, "feedback_type", FEEDBACK_TYPES)
    if creating:
        values.setdefault("reporter_name", g.user.real_name)
    return values


@bp.get("/tickets")
@require_login()
def list_tickets():
    return ok(paginate(filtered_tickets(), Ticket.to_dict))


@bp.post("/tickets")
@require_login()
def create_ticket():
    data = body()
    auto = boolean(data, "auto_analyze", True)
    ticket = Ticket(**editor_fields(data, creating=True))
    if not auto:
        for key in ("category", "priority"):
            if key in data:
                setattr(ticket, key, choice(data, key, FILTERS[key]))
    record_creation(ticket, g.user)
    if auto:
        apply_analysis(ticket, g.user)
    db.session.commit()
    return ok(ticket.to_dict(include_logs=True), 201)


@bp.get("/tickets/<int:ticket_id>")
@require_login()
def detail(ticket_id):
    return ok(get_ticket(ticket_id).to_dict(include_logs=True))


@bp.put("/tickets/<int:ticket_id>")
@require_login("admin")
def edit_ticket(ticket_id):
    ticket = get_ticket(ticket_id)
    data = body()
    fields = editor_fields(data)
    manual = {}
    for key in ("category", "sentiment", "priority"):
        if key in data:
            manual[key] = choice(data, key, FILTERS[key])
    if "sentiment_score" in data:
        score = data["sentiment_score"]
        if type(score) not in (int, float) or not 0 <= score <= 1:
            raise ApiError("sentiment_score 应为 0 至 1 的数值")
        manual["sentiment_score"] = score
    if not fields and not manual:
        raise ApiError("缺少可修改的字段，状态与处理人需通过流转接口修改")
    changed = any(key in fields and fields[key] != getattr(ticket, key)
                  for key in ("title", "content", "feedback_type"))
    for key, value in fields.items():
        setattr(ticket, key, value)
    log_action(ticket, g.user, "update", ticket.status, "管理员更新工单信息", now())
    if boolean(data, "auto_analyze", changed):
        apply_analysis(ticket, g.user)
    elif changed:
        ticket.analysis_source, ticket.ai_keywords = "pending", "[]"
        ticket.ai_summary = ticket.ai_suggested_reply = ""
        ticket.category, ticket.priority = "其他", "medium"
        ticket.sentiment, ticket.sentiment_score = "neutral", 0.5
    for key, value in manual.items():
        setattr(ticket, key, value)
    db.session.commit()
    return ok(ticket.to_dict(include_logs=True))


@bp.delete("/tickets/<int:ticket_id>")
@require_login("admin")
def delete_ticket(ticket_id):
    db.session.delete(get_ticket(ticket_id))
    db.session.commit()
    return ok({"id": ticket_id})


@bp.post("/tickets/preview-analyze")
@require_login()
def preview():
    data = body()
    result = analyze_ticket(string(data, "title", 150), string(data, "content", 10000, required=True),
                            choice(data, "feedback_type", FEEDBACK_TYPES, "complaint"))
    return ok(result)


@bp.post("/tickets/<int:ticket_id>/analyze")
@require_login()
def analyze(ticket_id):
    ticket = get_ticket(ticket_id)
    apply_analysis(ticket, g.user)
    db.session.commit()
    return ok(ticket.to_dict(include_logs=True))


@bp.post("/tickets/batch-analyze")
@require_login()
def batch_analyze():
    data = body()
    ids = data.get("ids", data.get("ticket_ids"))
    if not isinstance(ids, list) or not 1 <= len(ids) <= 50:
        raise ApiError("请提交 1 至 50 个工单 ID")
    unique_ids = dict.fromkeys(integer(i, "ids") for i in ids)
    # 全部校验通过后再发出分析请求，避免越权或只更新部分工单。
    tickets = [get_ticket(i) for i in unique_ids]
    config = get_settings()
    for ticket in tickets:
        apply_analysis(ticket, g.user, config)
    db.session.commit()
    return ok({"count": len(tickets), "items": [t.to_dict() for t in tickets]})


@bp.post("/tickets/<int:ticket_id>/transition")
@require_login("handler", "admin")
def change_status(ticket_id):
    ticket = get_ticket(ticket_id)
    data = body()
    action = choice(data, "action", TRANSITIONS)
    assignee = None
    if action == "assign":
        assignee = db.session.get(User, integer(data.get("assignee_id"), "assignee_id"))
    transition(ticket, action, g.user, assignee=assignee,
               comment=string(data, "comment", 2000),
               resolution_note=string(data, "resolution_note", 2000))
    db.session.commit()
    return ok(ticket.to_dict(include_logs=True))


def safe_cell(value):
    # 电子表格打开 CSV 时，避免把用户输入当作公式执行。
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


@bp.get("/tickets/export")
@require_login()
def export():
    columns = {"ticket_no": "工单编号", "title": "标题", "content": "反馈内容", "source": "来源",
               "feedback_type": "反馈类型", "reporter_name": "反馈人", "reporter_contact": "联系方式",
               "category": "类别", "sentiment": "情感", "sentiment_score": "情感置信度",
               "priority": "优先级", "status": "状态", "creator_name": "创建人", "assignee_name": "处理人",
               "ai_summary": "分析摘要", "ai_keywords": "关键词", "ai_suggested_reply": "建议回复",
               "analysis_source": "分析来源", "resolution_note": "处理结果", "created_at": "创建时间",
               "updated_at": "更新时间", "resolved_at": "解决时间", "closed_at": "关闭时间"}
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(columns.values())
    for ticket in db.session.scalars(filtered_tickets()):
        row = ticket.to_dict()
        row["ai_keywords"] = "、".join(row["ai_keywords"])
        writer.writerow([safe_cell(row[key]) for key in columns])
    return Response(buffer.getvalue().encode("utf-8-sig"), content_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="tickets.csv"'})
