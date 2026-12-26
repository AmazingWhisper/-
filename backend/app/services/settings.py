import json
from urllib.parse import urlsplit

from flask import current_app
from sqlalchemy import select

from ..common import ApiError, boolean, integer, string
from ..extensions import db
from ..models import SystemSetting

KEYS = ("enabled", "base_url", "model", "api_key", "timeout")


def get_settings():
    config = {key: current_app.config["LLM_" + key.upper()] for key in KEYS}
    rows = db.session.scalars(select(SystemSetting).where(SystemSetting.key.in_(KEYS)))
    for row in rows:
        config[row.key] = json.loads(row.value)
    return config


def public_settings(config):
    values = config.copy()
    key = values.pop("api_key")
    values["has_api_key"] = bool(key)
    values["api_key_masked"] = ("********" + (key[-4:] if len(key) > 8 else "")) if key else ""
    return values


def merge_settings(data):
    """测试连接和保存共用校验逻辑，空密钥表示保留原值。"""
    current = get_settings()
    config = current.copy()
    config["enabled"] = boolean(data, "enabled", current["enabled"])
    config["timeout"] = integer(data.get("timeout", current["timeout"]), "timeout", 120)
    config["model"] = string(data, "model", 120, current["model"], required=True)
    url = string(data, "base_url", 500, current["base_url"], required=True).rstrip("/")
    try:
        parsed = urlsplit(url)
        if (parsed.scheme not in ("https", "http") or not parsed.hostname
                or parsed.username is not None or parsed.query or parsed.fragment
                or parsed.port == 0 or any(c.isspace() for c in url)):
            raise ValueError
    except ValueError:
        raise ApiError("base_url 应为不包含凭证、查询参数和片段的 HTTP(S) 地址") from None
    config["base_url"] = url
    key = string(data, "api_key", 2048)
    if key and (not key.isascii() or not key.isprintable() or key.startswith("****")):
        raise ApiError("请填写有效的 API 密钥")
    if boolean(data, "clear_api_key"):
        config["api_key"] = ""
    elif key:
        config["api_key"] = key
    elif url != current["base_url"].rstrip("/") and current["api_key"]:
        raise ApiError("变更接口地址时请重新提供密钥或明确清除原密钥")
    return config


def save_settings(config, data):
    for key in KEYS:
        # 没有提交新密钥时，不把环境变量中的密钥写入数据库。
        if key == "api_key" and not (data.get("api_key", "").strip() or data.get("clear_api_key")):
            continue
        db.session.merge(SystemSetting(key=key, value=json.dumps(config[key], ensure_ascii=False)))
    db.session.commit()
