import re

from flask import Blueprint, g, request
from sqlalchemy import select

from ..auth import issue_token, require_login
from ..common import ApiError, body, boolean, choice, ok, string
from ..extensions import db
from ..models import ROLES, Ticket, User

bp = Blueprint("users", __name__)


def update_fields(user, data, creating=False):
    if creating or "username" in data:
        name = string(data, "username", 50, required=True)
        if not re.fullmatch(r"[\w.-]{3,50}", name):
            raise ApiError("用户名需为 3 至 50 位文字、数字、下划线、点或短横线")
        existing = db.session.scalar(select(User).where(User.username == name))
        if existing and existing.id != user.id:
            raise ApiError("用户名已存在", 409)
        user.username = name
    if creating or "password" in data:
        password = data.get("password")
        if not isinstance(password, str) or not password.strip() or not 6 <= len(password) <= 128:
            raise ApiError("密码长度需为 6 至 128 位且不能全为空格")
        user.set_password(password)
    if creating or "real_name" in data:
        user.real_name = string(data, "real_name", 50, user.username, required=True)
    if "department" in data:
        user.department = string(data, "department", 80)
    if "email" in data:
        email = string(data, "email", 120)
        if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ApiError("邮箱格式不正确")
        user.email = email
    if "role" in data:
        user.role = choice(data, "role", ROLES)
    if "is_active" in data:
        user.is_active = boolean(data, "is_active")


def create_user(data):
    user = User()
    update_fields(user, data, creating=True)
    db.session.add(user)
    db.session.commit()
    return user


def login_result(user):
    return {"token": issue_token(user), "user": user.to_dict()}


@bp.post("/auth/register")
def register():
    data = body()
    if data.get("role", "user") != "user" or "is_active" in data:
        raise ApiError("注册仅支持普通用户，不能指定账号状态", 403)
    return ok(login_result(create_user(data)), 201)


@bp.post("/auth/login")
def login():
    data = body()
    username = string(data, "username", 50, required=True)
    password = data.get("password")
    if not isinstance(password, str) or not 1 <= len(password) <= 128:
        raise ApiError("请输入正确格式的密码")
    user = db.session.scalar(select(User).where(User.username == username))
    if not user or not user.check_password(password):
        raise ApiError("用户名或密码错误", 401)
    if not user.is_active:
        raise ApiError("账号已停用", 403)
    return ok(login_result(user))


@bp.get("/auth/me")
@require_login()
def me():
    return ok(g.user.to_dict())


@bp.get("/users")
@require_login("admin", "handler")
def user_list():
    stmt = select(User).order_by(User.id)
    role = request.args.get("role")
    if role:
        stmt = stmt.where(User.role == choice(request.args, "role", ROLES))
    if g.user.role == "handler":
        if role != "handler":
            raise ApiError("处理人员仅可查询可用的处理人列表", 403)
        users = db.session.scalars(stmt.where(User.is_active.is_(True)))
        return ok([{"id": u.id, "username": u.username, "real_name": u.real_name,
                    "department": u.department, "role": u.role, "is_active": True} for u in users])
    return ok([u.to_dict() for u in db.session.scalars(stmt)])


@bp.post("/users")
@require_login("admin")
def add_user():
    return ok(create_user(body()).to_dict(), 201)


@bp.put("/users/<int:user_id>")
@require_login("admin")
def edit_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        raise ApiError("用户不存在", 404)
    was_handler = user.role == "handler"
    update_fields(user, body())
    if user_id == g.user.id and (not user.is_active or user.role != "admin"):
        raise ApiError("不能停用自己或取消自己的管理员权限", 409)
    if was_handler and (not user.is_active or user.role != "handler"):
        active_ticket = select(Ticket.id).where(
            Ticket.assignee_id == user.id, Ticket.status.in_(("assigned", "processing"))
        ).limit(1)
        if db.session.scalar(active_ticket):
            raise ApiError("该用户仍有待处理的工单，请先完成处理", 409)
    db.session.commit()
    return ok(user.to_dict())
