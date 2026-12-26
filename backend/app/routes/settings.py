from flask import Blueprint

from ..auth import require_login
from ..common import body, ok
from ..services.llm_service import test_connection
from ..services.settings import get_settings, merge_settings, public_settings, save_settings

bp = Blueprint("settings", __name__)


@bp.get("/settings/llm")
@require_login("admin")
def read_llm():
    return ok(public_settings(get_settings()))


@bp.put("/settings/llm")
@require_login("admin")
def update_llm():
    data = body()
    config = merge_settings(data)
    save_settings(config, data)
    return ok(public_settings(config))


@bp.post("/settings/llm/test")
@require_login("admin")
def check_llm():
    return ok(test_connection(merge_settings(body(optional=True))))
