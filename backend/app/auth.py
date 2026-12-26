from functools import wraps

from flask import current_app, g, request
from itsdangerous import BadData, URLSafeTimedSerializer

from .common import ApiError
from .extensions import db
from .models import User


def serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="ticket-login")


def issue_token(user):
    return serializer().dumps(user.id)


def require_login(*roles):
    """每次重新读取用户，禁用账号或调整角色后立即生效。"""
    def decorate(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            scheme, _, token = request.headers.get("Authorization", "").partition(" ")
            if scheme.lower() != "bearer" or not token:
                raise ApiError("请先登录", 401)
            try:
                user_id = serializer().loads(token, max_age=current_app.config["TOKEN_MAX_AGE"])
            except BadData:
                raise ApiError("登录凭证无效或已过期", 401) from None
            g.user = db.session.get(User, user_id)
            if not g.user or not g.user.is_active:
                raise ApiError("账号不存在或已停用", 401)
            if roles and g.user.role not in roles:
                raise ApiError("无权执行此操作", 403)
            return view(*args, **kwargs)
        return wrapper
    return decorate
