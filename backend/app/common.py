"""统一响应、错误处理与常用参数校验。"""

from flask import current_app, jsonify, request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from werkzeug.exceptions import HTTPException

from .extensions import db


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def ok(data=None, status=200):
    return jsonify(code=0, message="ok", data=data), status


def register_errors(app):
    @app.errorhandler(Exception)
    def handle_error(error):
        db.session.rollback()
        if isinstance(error, ApiError):
            status, message = error.status, str(error)
        elif isinstance(error, HTTPException):
            status, message = error.code, error.description
        elif isinstance(error, StaleDataError):
            status, message = 409, "工单已被其他人修改，请刷新后重试"
        elif isinstance(error, IntegrityError):
            status, message = 409, "数据重复或关联记录无效"
        else:
            current_app.logger.exception("请求处理失败")
            status, message = 500, "服务器内部错误"
        return jsonify(code=status, message=message, data=None), status


def body(optional=False):
    if optional and not request.get_data():
        return {}
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("请提交 JSON 对象")
    return data


def string(data, key, limit, default="", required=False):
    value = data.get(key, default)
    if not isinstance(value, str) or (required and not value.strip()):
        raise ApiError(f"{key} 应为{'非空' if required else ''}字符串")
    if len(value.strip()) > limit:
        raise ApiError(f"{key} 长度不得超过 {limit} 个字符")
    return value.strip()


def choice(data, key, choices, default=None):
    value = data.get(key, default)
    if not isinstance(value, str) or value not in choices:
        raise ApiError(f"{key} 可选值为 {', '.join(choices)}")
    return value


def boolean(data, key, default=False):
    value = data.get(key, default)
    if type(value) is not bool:
        raise ApiError(f"{key} 应为布尔值")
    return value


def integer(value, key, maximum=2147483647):
    if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 10:
        value = int(value)
    if type(value) is not int or not 1 <= value <= maximum:
        raise ApiError(f"{key} 应为 1 至 {maximum} 的整数")
    return value


def paginate(stmt, serialize):
    page = integer(request.args.get("page", 1), "page")
    size = integer(request.args.get("page_size", 10), "page_size", 100)
    total = db.session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = db.session.scalars(stmt.limit(size).offset((page - 1) * size))
    return {"items": [serialize(row) for row in rows], "total": total,
            "page": page, "page_size": size, "pages": (total + size - 1) // size}
