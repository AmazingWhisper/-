import csv
import io
import json
from unittest.mock import Mock

import pytest
import requests
from sqlalchemy import func, select

from app import create_app, database_url
from app.extensions import db
from app.models import STATUSES, SummaryReport, Ticket, TicketLog, User, now
from app.seed import seed_demo

LOGIN = {"admin": "admin123", "handler1": "handler123", "handler2": "handler123", "user1": "user123"}
NEW = {"title": "支付时重复扣款", "content": "只下了一次单，却有两条支付记录，请核查。"}
MODEL = {"enabled": True, "base_url": "https://example.com/v1", "model": "demo",
         "timeout": 7, "api_key": "test-key-123456"}
RESULT = {"category": "账号与支付", "sentiment": "negative", "sentiment_score": 0.99,
          "priority": "urgent", "summary": "用户反馈重复扣款。", "keywords": ["支付", "扣款", "订单"],
          "suggested_reply": "您好，我们会尽快为您核查交易记录。"}


@pytest.fixture
def app(monkeypatch):
    # 测试永远不访问真实模型，也不会读写演示数据库。
    monkeypatch.setattr(requests, "post", Mock(side_effect=AssertionError("不应调用外部接口")))
    return create_app({
        "TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "SECRET_KEY": "test-only", "SEED_DEMO": True, "TOKEN_MAX_AGE": 3600,
        "LLM_ENABLED": False, "LLM_API_KEY": "", "LLM_TIMEOUT": 20,
        "LLM_BASE_URL": "https://example.com/v1", "LLM_MODEL": "demo",
        "CORS_ORIGINS": ["http://localhost:5173"],
    })


@pytest.fixture
def client(app):
    return app.test_client()


def result(response, status=200):
    assert response.status_code == status, response.get_data(as_text=True)[:800]
    payload = response.get_json()
    assert set(payload) == {"code", "message", "data"}
    if status >= 400:
        assert payload["code"] == status and payload["message"] and payload["data"] is None
    else:
        assert payload["code"] == 0 and payload["message"] == "ok"
    return payload["data"]


def auth(client, name="admin"):
    data = result(client.post("/api/auth/login", json={"username": name, "password": LOGIN[name]}))
    assert data["user"]["username"] == name and "password_hash" not in data["user"]
    return {"Authorization": "Bearer " + data["token"]}


def create(client, headers, **extra):
    return result(client.post("/api/tickets", json={**NEW, **extra}, headers=headers), 201)


def model_response(value):
    message = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return Mock(status_code=200, json=lambda: {"choices": [{"message": {"content": message}}]})


def test_login_register_and_users(app, client):
    result(client.get("/api/auth/me"), 401)
    result(client.get("/api/auth/me", headers={"Authorization": "Bearer broken"}), 401)
    result(client.post("/api/auth/login", json={"username": "admin", "password": "wrong"}), 401)
    account = {"username": "student", "password": "abc123", "real_name": "陈同学"}
    result(client.post("/api/auth/register", json={**account, "role": "admin"}), 403)
    new = result(client.post("/api/auth/register", json=account), 201)
    result(client.post("/api/auth/register", json=account), 409)
    headers = {"Authorization": "Bearer " + new["token"]}
    assert result(client.get("/api/auth/me", headers=headers))["role"] == "user"
    result(client.get("/api/users", headers=headers), 403)
    admin = auth(client)
    handler = auth(client, "handler1")
    result(client.get("/api/users", headers=handler), 403)
    staff = result(client.get("/api/users?role=handler", headers=handler))
    assert [u["real_name"] for u in staff] == ["张敏", "李强"]
    created = result(client.post("/api/users", headers=admin, json={
        "username": "tester", "password": "abc123", "role": "handler"}), 201)
    assert created["role"] == "handler"
    url = f"/api/users/{new['user']['id']}"
    edited = result(client.put(url, headers=admin, json={"is_active": False, "department": "市场部"}))
    assert edited["department"] == "市场部" and not edited["is_active"]
    result(client.get("/api/auth/me", headers=headers), 401)
    result(client.post("/api/auth/login", json=account), 403)
    result(client.put("/api/users/1", headers=admin, json={"role": "user"}), 409)
    with app.app_context():
        user = db.session.get(User, created["id"])
        assert user.password_hash != "abc123" and user.check_password("abc123")
    app.config["TOKEN_MAX_AGE"] = -1
    result(client.get("/api/auth/me", headers=admin), 401)


def test_seed_idempotent_and_consistent(app):
    with app.app_context():
        seed_demo()
        assert db.session.scalar(select(func.count(User.id))) == 4
        tickets = db.session.scalars(select(Ticket)).all()
        assert len(tickets) == len({t.ticket_no for t in tickets}) == 28
        assert {t.status for t in tickets} == set(STATUSES)
        assert len({t.category for t in tickets}) == 8
        assert len({t.priority for t in tickets}) == 4
        assert len({t.sentiment for t in tickets}) == 3
        for ticket in tickets:
            assert 0 <= (now().date() - ticket.created_at.date()).days < 30
            assert ticket.logs[0].action == "create"
            assert ticket.logs[-1].to_status == ticket.status
            assert ticket.created_at <= ticket.updated_at <= now()
            assert all(a.to_status == b.from_status for a, b in zip(ticket.logs, ticket.logs[1:]))
        reports = db.session.scalars(select(SummaryReport)).all()
        assert len(reports) == 1 and reports[0].ticket_count == len(tickets)


def test_create_preview_analysis_and_edit(app, client):
    headers = auth(client, "user1")
    admin = auth(client)
    preview = result(client.post("/api/tickets/preview-analyze", headers=headers, json=NEW))
    assert preview["analysis_source"] == "fallback"
    assert preview["category"] == "账号与支付" and preview["priority"] == "urgent"
    assert preview["sentiment"] == "negative" and 0 <= preview["sentiment_score"] <= 1
    assert 3 <= len(preview["keywords"]) <= 5
    with app.app_context():
        assert db.session.scalar(select(func.count(Ticket.id))) == 28
    ticket = create(client, headers, auto_analyze=False, creator_id=1, status="closed")
    url = f"/api/tickets/{ticket['id']}"
    assert ticket["creator_id"] == 4 and ticket["status"] == "pending"
    assert ticket["analysis_source"] == "pending" and ticket["ai_keywords"] == []
    analyzed = result(client.post(url + "/analyze", headers=headers))
    assert analyzed["ai_keywords"] == preview["keywords"]
    assert analyzed["ai_summary"] == preview["summary"]
    assert [log["action"] for log in analyzed["logs"]] == ["create", "analyze"]
    result(client.put(url, headers=headers, json={"title": "不同标题"}), 403)
    result(client.delete(url, headers=headers), 403)
    result(client.put(url, headers=admin, json={"status": "closed"}), 400)
    edited = result(client.put(url, headers=admin, json={"priority": "low"}))
    assert edited["priority"] == "low" and edited["analysis_source"] == "fallback"
    edited = result(client.put(url, headers=admin, json={"content": "更改描述", "auto_analyze": False}))
    assert edited["analysis_source"] == "pending" and not edited["ai_summary"]
    result(client.delete(url, headers=admin))
    result(client.get(url, headers=admin), 404)
    with app.app_context():
        assert not db.session.scalar(select(TicketLog).where(TicketLog.ticket_id == ticket["id"]))


def test_ticket_scope_filters_batch_and_csv(client):
    user, admin = auth(client, "user1"), auth(client)
    other = create(client, admin, title="内部反馈", auto_analyze=False)
    own = create(client, user, title="=支付时重复扣款", reporter_contact="a,b")
    assert own["analysis_source"] == "fallback"
    their_url = f"/api/tickets/{other['id']}"
    result(client.get(their_url, headers=user), 403)
    result(client.post(their_url + "/analyze", headers=user), 403)
    pending = create(client, user, auto_analyze=False)
    batch_url = "/api/tickets/batch-analyze"
    result(client.post(batch_url, headers=user, json={"ids": [pending["id"], other["id"]]}), 403)
    unchanged = result(client.get(f"/api/tickets/{pending['id']}", headers=user))
    assert unchanged["analysis_source"] == "pending"
    done = result(client.post(batch_url, headers=admin, json={"ids": [other["id"], pending["id"], pending["id"]]}))
    assert done["count"] == 2 and all(t["analysis_source"] == "fallback" for t in done["items"])
    query = {"keyword": own["ticket_no"], "category": "账号与支付", "sentiment": "negative",
             "status": "pending", "priority": "urgent", "feedback_type": "complaint", "page_size": 1}
    page = result(client.get("/api/tickets", headers=user, query_string=query))
    assert page["total"] == 1 and page["items"][0]["id"] == own["id"]
    page = result(client.get("/api/tickets?assignee_id=2", headers=admin))
    assert page["total"] > 0 and all(t["assignee_id"] == 2 for t in page["items"])
    all_mine = result(client.get("/api/tickets?page_size=100", headers=user))
    assert all(t["creator_id"] == 4 for t in all_mine["items"])
    csv_file = client.get("/api/tickets/export?page_size=1", headers=user)
    assert csv_file.status_code == 200 and csv_file.data.startswith(b"\xef\xbb\xbf")
    rows = list(csv.DictReader(io.StringIO(csv_file.data.decode("utf-8-sig"))))
    assert len(rows) == all_mine["total"] and other["ticket_no"] not in {r["工单编号"] for r in rows}
    row = next(r for r in rows if r["工单编号"] == own["ticket_no"])
    assert row["标题"].startswith("'=") and row["联系方式"] == "a,b"


def test_transition_state_machine(client):
    admin, h1, h2 = auth(client), auth(client, "handler1"), auth(client, "handler2")
    user = auth(client, "user1")
    ticket = create(client, user, auto_analyze=False)
    url = f"/api/tickets/{ticket['id']}/transition"

    def step(action, operator=admin, status=200, **values):
        return result(client.post(url, json={"action": action, **values}, headers=operator), status)

    step("assign", user, 403, assignee_id=2)
    step("resolve", status=409, resolution_note="跳过分派")
    step("assign", status=400, assignee_id=4)
    assert step("assign", assignee_id=2)["assignee_name"] == "张敏"
    step("start", h2, 403)
    step("close", status=409)
    assert step("start", h1)["status"] == "processing"
    step("resolve", h1, 400)
    solved = step("resolve", h1, resolution_note="已核查账单并退款")
    assert solved["status"] == "resolved" and solved["resolved_at"]
    closed = step("close")
    assert closed["closed_at"] and closed["status"] == "closed"
    step("start", h1, 409)
    reopened = step("reopen", comment="用户补充新凭证")
    assert reopened["status"] == "pending" and reopened["assignee_id"] is None
    assert not any(reopened[k] for k in ("resolved_at", "closed_at", "resolution_note"))
    step("reject", status=400)
    assert step("reject", comment="重复工单")["status"] == "rejected"
    last = step("reopen")
    assert [log["action"] for log in last["logs"]] == [
        "create", "assign", "start", "resolve", "close", "reopen", "reject", "reopen"
    ]
    assert last["logs"][3]["operator_name"] == "张敏"


def test_overview_and_reports(client):
    staff = auth(client, "handler1")
    user = auth(client, "user1")
    data = result(client.get("/api/analytics/overview?days=30", headers=staff))
    kpi = data["kpi"]
    assert kpi["total"] == 28 and kpi["avg_resolve_hours"] > 0
    assert kpi["ai_analyzed_ratio"] == round(27 / 28, 4)
    assert 0 < kpi["negative_ratio"] < 1
    for group in ("by_category", "by_status", "by_priority", "by_sentiment"):
        assert sum(i["value"] for i in data[group]) == 28
    assert len(data["trend"]) == 30 and sum(i["total"] for i in data["trend"]) == 28
    assert sum(i["resolved"] for i in data["trend"]) == kpi["resolved"] + kpi["closed"]
    mine = result(client.get("/api/analytics/overview", headers=user))
    assert mine["kpi"]["total"] == result(client.get("/api/tickets", headers=user))["total"] < 28
    result(client.post("/api/reports/generate", headers=user), 403)
    result(client.get("/api/reports", headers=user), 403)
    report = result(client.post("/api/reports/generate", headers=staff, json={"days": 30}), 201)
    assert report["ticket_count"] == 28 and report["source"] == "fallback"
    assert report["recommendations"] and report["top_issues"] and report["content"]
    assert result(client.get("/api/reports", headers=staff))["total"] == 2
    empty = {"start_date": "2000-01-01", "end_date": "2000-01-02"}
    data = result(client.get("/api/analytics/overview", headers=staff, query_string=empty))
    assert len(data["trend"]) == 2 and not any(data["kpi"].values())
    assert result(client.post("/api/reports/generate", headers=staff, json=empty), 201)["ticket_count"] == 0


def test_settings_masking_and_connection(client, monkeypatch):
    admin, handler = auth(client), auth(client, "handler1")
    path = "/api/settings/llm"
    result(client.get(path, headers=handler), 403)
    result(client.put(path, headers=handler, json=MODEL), 403)
    result(client.post(path + "/test", headers=handler), 403)
    result(client.post(path + "/test", headers=admin), 400)
    result(client.put(path, headers=admin, json={"timeout": 0}), 400)
    result(client.put(path, headers=admin, json={"base_url": "wrong"}), 400)
    saved = result(client.put(path, headers=admin, json=MODEL))
    assert saved["has_api_key"] and saved["api_key_masked"].endswith("3456")
    assert "api_key" not in saved and MODEL["api_key"] not in str(saved)
    updated = result(client.put(path, headers=admin, json={"api_key": "", "timeout": 12}))
    assert updated["has_api_key"] and updated["timeout"] == 12
    result(client.post(path + "/test", headers=admin, json={"base_url": "https://example.org"}), 400)
    post = Mock(return_value=model_response("OK"))
    monkeypatch.setattr(requests, "post", post)
    tested = result(client.post(path + "/test", headers=admin, json={"model": "temporary"}))
    assert tested["success"] and tested["model"] == "temporary"
    assert result(client.get(path, headers=admin))["model"] == MODEL["model"]
    post.side_effect = requests.Timeout("超时")
    result(client.post(path + "/test", headers=admin), 504)
    post.side_effect = requests.ConnectionError(MODEL["api_key"])
    failure = client.post(path + "/test", headers=admin)
    result(failure, 502)
    assert MODEL["api_key"] not in failure.get_data(as_text=True)
    cleared = result(client.put(path, headers=admin, json={"clear_api_key": True}))
    assert not cleared["has_api_key"] and not cleared["api_key_masked"]


def test_model_success_and_failure_fallback(client, monkeypatch):
    admin = auth(client)
    result(client.put("/api/settings/llm", headers=admin, json={"enabled": True}))
    assert create(client, admin)["analysis_source"] == "fallback"
    result(client.put("/api/settings/llm", headers=admin, json=MODEL))
    post = Mock(return_value=model_response(RESULT))
    monkeypatch.setattr(requests, "post", post)
    ticket = create(client, admin, reporter_contact="private@example.com")
    assert ticket["analysis_source"] == "llm" and ticket["ai_summary"] == RESULT["summary"]
    assert post.call_args.args[0] == MODEL["base_url"] + "/chat/completions"
    args = post.call_args.kwargs
    assert args["timeout"] == 7 and args["headers"]["Authorization"] == "Bearer " + MODEL["api_key"]
    assert args["json"]["model"] == "demo" and "private@example.com" not in str(args["json"])
    post.return_value = model_response({"content": "本期需重点关注支付纠纷。", "recommendations": ["及时对账"]})
    report = result(client.post("/api/reports/generate", headers=admin), 201)
    assert report["source"] == "llm" and report["recommendations"] == ["及时对账"]
    assert report["top_issues"] and report["ticket_count"] == 30
    for invalid in ("非 JSON", {}, {**RESULT, "sentiment_score": 3}, {**RESULT, "keywords": []}):
        post.return_value = model_response(invalid)
        preview = result(client.post("/api/tickets/preview-analyze", headers=admin, json=NEW))
        assert preview["analysis_source"] == "fallback"
    post.side_effect = requests.Timeout()
    assert create(client, admin)["analysis_source"] == "fallback"
    assert result(client.post("/api/reports/generate", headers=admin), 201)["source"] == "fallback"


def test_errors_and_cors(client):
    headers = auth(client)
    for query in ("page=-1", "status=bad", "page_size=101", "assignee_id=hello"):
        result(client.get("/api/tickets?" + query, headers=headers), 400)
    result(client.get("/api/analytics/overview?days=0", headers=headers), 400)
    result(client.get("/api/not-found"), 404)
    result(client.post("/api/tickets", json=[], headers=headers), 400)
    result(client.post("/api/tickets", json={"title": "缺少内容"}, headers=headers), 400)
    result(client.post("/api/tickets", json={**NEW, "auto_analyze": "false"}, headers=headers), 400)
    result(client.post("/api/tickets/batch-analyze", json={"ids": []}, headers=headers), 400)
    origin = "http://localhost:5173"
    preflight = client.options("/api/tickets", headers={"Origin": origin,
                               "Access-Control-Request-Method": "POST",
                               "Access-Control-Request-Headers": "Authorization,Content-Type"})
    assert preflight.headers["Access-Control-Allow-Origin"] == origin
    assert "authorization" in preflight.headers["Access-Control-Allow-Headers"].lower()
    assert "Access-Control-Allow-Origin" not in client.get("/api/tickets", headers={"Origin": "https://example.org"}).headers


def test_empty_database_and_mysql_config():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://", "SEED_DEMO": False})
    with app.app_context():
        assert db.session.scalar(select(func.count(User.id))) == 0
    uri = database_url("mysql://local:password@localhost/tickets", app.instance_path)
    assert uri == "mysql+pymysql://local:password@localhost/tickets?charset=utf8mb4"
