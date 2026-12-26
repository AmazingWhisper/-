import os
import secrets
from pathlib import Path

from flask import Flask, send_from_directory
from sqlalchemy.engine import make_url

from .common import register_errors
from .extensions import db, init_extensions


def database_url(uri, instance_path):
    url = make_url(uri)
    if url.drivername == "mysql":
        url = url.set(drivername="mysql+pymysql")
    if url.get_backend_name() == "mysql":
        if "charset" not in url.query:
            url = url.update_query_dict({"charset": "utf8mb4"})
    elif url.get_backend_name() == "sqlite" and url.database not in ("", None, ":memory:"):
        path = Path(instance_path) / url.database
        path.parent.mkdir(exist_ok=True, parents=True)
        url = url.set(database=str(path))
    return url.render_as_string(hide_password=False)


def create_app(config=None):
    app = Flask(__name__)
    env_file = Path(app.root_path).parent / ".env"
    if env_file.is_file():
        from dotenv import load_dotenv
        load_dotenv(env_file)

    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
        TOKEN_MAX_AGE=int(os.getenv("TOKEN_MAX_AGE", "86400")),
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///tickets.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
        MAX_CONTENT_LENGTH=1024 * 1024,
        SEED_DEMO=os.getenv("SEED_DEMO", "true").lower() in ("true", "1", "yes"),
        CORS_ORIGINS=[s.strip() for s in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",") if s.strip()],
        LLM_ENABLED=os.getenv("LLM_ENABLED", "false").lower() in ("true", "1", "yes"),
        LLM_BASE_URL=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
        LLM_MODEL=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        LLM_API_KEY=os.getenv("LLM_API_KEY", ""),
        LLM_TIMEOUT=int(os.getenv("LLM_TIMEOUT", "20")),
    )
    if config:
        app.config.update(config)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url(
        app.config["SQLALCHEMY_DATABASE_URI"], app.instance_path
    )
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    init_extensions(app)
    register_errors(app)

    from .routes import analytics, settings, tickets, users
    from .seed import seed_demo

    for module in (users, tickets, analytics, settings):
        app.register_blueprint(module.bp, url_prefix="/api")

    dist_dir = Path(app.root_path).resolve().parent.parent / "frontend" / "dist"
    if dist_dir.is_dir():
        @app.get("/", defaults={"path": ""})
        @app.get("/<path:path>")
        def serve_spa(path):
            if path.startswith("api/") or path == "api":
                from .common import ApiError
                raise ApiError("接口不存在", 404)
            target = (dist_dir / path).resolve()
            if path and target.is_file() and dist_dir.resolve() in target.parents:
                return send_from_directory(dist_dir, path)
            return send_from_directory(dist_dir, "index.html")

    with app.app_context():
        db.create_all()
        if app.config["SEED_DEMO"]:
            seed_demo()
    return app
