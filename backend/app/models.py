import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, Column, DateTime, Float, ForeignKey,
    Integer, String, Text,
)
from sqlalchemy.orm import relationship
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db

ROLES = ("admin", "handler", "user")
FEEDBACK_TYPES = ("complaint", "suggestion", "consult", "praise")
SENTIMENTS = ("positive", "neutral", "negative")
PRIORITIES = ("low", "medium", "high", "urgent")
STATUSES = ("pending", "assigned", "processing", "resolved", "closed", "rejected")
CATEGORIES = ("产品质量", "物流配送", "售后服务", "账号与支付", "功能建议", "平台体验", "价格与发票", "其他")


def now():
    """统一按北京时间存储，避免服务器所在时区影响按日统计。"""
    return datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None)


def ticket_number():
    return f"GD{now():%Y%m%d}{uuid4().hex[:12].upper()}"


def as_dict(model, exclude=()):
    result = {}
    for column in model.__table__.columns:
        if column.name in exclude:
            continue
        value = getattr(model, column.name)
        if isinstance(value, datetime):
            value = value.isoformat(timespec="seconds")
        result[column.name] = value
    return result


class User(db.Model):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(50), nullable=False, unique=True)
    password_hash = Column(String(255), nullable=False)
    real_name = Column(String(50), nullable=False)
    role = Column(String(16), nullable=False, default="user", index=True)
    department = Column(String(80), nullable=False, default="")
    email = Column(String(120), nullable=False, default="")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=now)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return as_dict(self, exclude=("password_hash",))


class Ticket(db.Model):
    __tablename__ = "tickets"
    __table_args__ = (CheckConstraint("sentiment_score BETWEEN 0 AND 1"),)

    id = Column(Integer, primary_key=True)
    ticket_no = Column(String(32), nullable=False, unique=True, default=ticket_number)
    title = Column(String(150), nullable=False)
    content = Column(Text, nullable=False)
    source = Column(String(40), nullable=False, default="web")
    feedback_type = Column(String(16), nullable=False, default="complaint")
    reporter_name = Column(String(50), nullable=False, default="")
    reporter_contact = Column(String(100), nullable=False, default="")
    category = Column(String(40), nullable=False, default="其他", index=True)
    sentiment = Column(String(16), nullable=False, default="neutral")
    sentiment_score = Column(Float, nullable=False, default=0.5)
    priority = Column(String(16), nullable=False, default="medium")
    ai_summary = Column(Text, nullable=False, default="")
    ai_keywords = Column(Text, nullable=False, default="[]")
    ai_suggested_reply = Column(Text, nullable=False, default="")
    analysis_source = Column(String(16), nullable=False, default="pending")
    status = Column(String(16), nullable=False, default="pending", index=True)
    creator_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    assignee_id = Column(Integer, ForeignKey("users.id"), index=True)
    resolution_note = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=now, index=True)
    updated_at = Column(DateTime, nullable=False, default=now, onupdate=now)
    resolved_at = Column(DateTime)
    closed_at = Column(DateTime)

    # 两人同时提交时，阻止后提交的事务覆盖已完成的流转。
    version = Column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}

    creator = relationship(User, foreign_keys=[creator_id], lazy="joined")
    assignee = relationship(User, foreign_keys=[assignee_id], lazy="joined")
    logs = relationship("TicketLog", cascade="all, delete-orphan",
                        order_by="TicketLog.created_at, TicketLog.id")

    def to_dict(self, include_logs=False):
        data = as_dict(self, exclude=("version",))
        data["ai_keywords"] = json.loads(self.ai_keywords)
        data["creator_name"] = self.creator.real_name
        data["assignee_name"] = self.assignee.real_name if self.assignee else None
        if include_logs:
            data["logs"] = [as_dict(log) for log in self.logs]
        return data


class TicketLog(db.Model):
    __tablename__ = "ticket_logs"

    id = Column(Integer, primary_key=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id", ondelete="CASCADE"),
                       nullable=False, index=True)
    action = Column(String(24), nullable=False)
    from_status = Column(String(16))
    to_status = Column(String(16), nullable=False)
    operator_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    operator_name = Column(String(50), nullable=False)
    comment = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=now)


class SummaryReport(db.Model):
    __tablename__ = "summary_reports"

    id = Column(Integer, primary_key=True)
    title = Column(String(150), nullable=False)
    date_range = Column(String(50), nullable=False)
    ticket_count = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    top_issues = Column(JSON, nullable=False)
    recommendations = Column(JSON, nullable=False)
    source = Column(String(16), nullable=False)
    operator_name = Column(String(50), nullable=False)
    created_at = Column(DateTime, nullable=False, default=now)


class SystemSetting(db.Model):
    __tablename__ = "system_settings"

    key = Column(String(50), primary_key=True)
    value = Column(Text, nullable=False)
    updated_at = Column(DateTime, nullable=False, default=now, onupdate=now)
