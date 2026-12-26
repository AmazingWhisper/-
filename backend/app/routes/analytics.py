from collections import Counter
from datetime import date, datetime, timedelta

from flask import Blueprint, g, request
from sqlalchemy import select

from ..auth import require_login
from ..common import ApiError, body, integer, ok, paginate, string
from ..extensions import db
from ..models import SummaryReport, Ticket, as_dict, now
from ..services.llm_service import generate_summary_report

bp = Blueprint("analytics", __name__)


def period(data):
    if "start_date" in data or "end_date" in data:
        try:
            start = date.fromisoformat(data["start_date"])
            end = date.fromisoformat(data["end_date"])
        except (KeyError, ValueError, TypeError):
            raise ApiError("请同时提供有效的 start_date 和 end_date（YYYY-MM-DD）") from None
        if start > end or (end - start).days >= 366 or end == date.max:
            raise ApiError("起止日期顺序不正确或超过 366 天")
    else:
        days = integer(data.get("days", 30), "days", 366)
        end = now().date()
        start = end - timedelta(days=days - 1)
    return start, end


def in_period(start, end):
    return (Ticket.created_at >= datetime.combine(start, datetime.min.time()),
            Ticket.created_at < datetime.combine(end + timedelta(days=1), datetime.min.time()))


def distribution(counts):
    return [{"name": name, "value": value} for name, value in counts.most_common()]


@bp.get("/analytics/overview")
@require_login()
def overview():
    start, end = period(request.args)
    stmt = select(Ticket.category, Ticket.sentiment, Ticket.status, Ticket.priority,
                  Ticket.analysis_source, Ticket.created_at, Ticket.resolved_at).where(*in_period(start, end))
    if g.user.role == "user":
        stmt = stmt.where(Ticket.creator_id == g.user.id)

    trend = {}
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        trend[day] = {"date": day.isoformat(), "total": 0, "negative": 0, "resolved": 0}
    counts = {key: Counter() for key in ("category", "sentiment", "status", "priority")}
    hours = []
    analyzed = 0
    for row in db.session.execute(stmt):
        for key, counter in counts.items():
            counter[getattr(row, key)] += 1
        point = trend[row.created_at.date()]
        point["total"] += 1
        point["negative"] += int(row.sentiment == "negative")
        analyzed += int(row.analysis_source in ("llm", "fallback"))
        if row.resolved_at:
            point["resolved"] += 1
            hours.append((row.resolved_at - row.created_at).total_seconds() / 3600)

    statuses = counts["status"]
    total = statuses.total()
    kpi = {key: statuses[key] for key in ("pending", "assigned", "processing", "resolved", "closed", "rejected")}
    kpi.update(total=total, avg_resolve_hours=round(sum(hours) / len(hours), 2) if hours else 0,
               negative_ratio=round(counts["sentiment"]["negative"] / total, 4) if total else 0,
               ai_analyzed_ratio=round(analyzed / total, 4) if total else 0)
    return ok({"kpi": kpi, "trend": list(trend.values()),
               **{"by_" + key: distribution(counter) for key, counter in counts.items()}})


@bp.get("/reports")
@require_login("admin", "handler")
def reports():
    stmt = select(SummaryReport).order_by(SummaryReport.created_at.desc(), SummaryReport.id.desc())
    return ok(paginate(stmt, as_dict))


@bp.post("/reports/generate")
@require_login("admin", "handler")
def generate():
    data = body(optional=True)
    start, end = period(data)
    date_range = f"{start} 至 {end}"
    title = string(data, "title", 150, f"投诉建议阶段报告（{date_range}）", required=True)
    tickets = db.session.scalars(select(Ticket).where(*in_period(start, end))
                                 .order_by(Ticket.created_at.desc(), Ticket.id.desc())).all()
    report = SummaryReport(title=title, date_range=date_range, ticket_count=len(tickets),
                           operator_name=g.user.real_name,
                           **generate_summary_report(tickets, date_range))
    db.session.add(report)
    db.session.commit()
    return ok(as_dict(report), 201)
