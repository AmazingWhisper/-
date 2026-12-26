"""仅在缺少对应 Flask 扩展时使用，便于离线运行 SQLite 示例。"""

from flask import current_app, g, request
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy.pool import StaticPool


class SQLiteDatabase:
    class Model(DeclarativeBase):
        pass

    def init_app(self, app):
        url = make_url(app.config["SQLALCHEMY_DATABASE_URI"])
        if url.get_backend_name() != "sqlite":
            raise RuntimeError("使用 MySQL 请先安装 requirements.txt 中的依赖")
        app.logger.warning("未安装 Flask-SQLAlchemy，当前使用原生 SQLAlchemy 和 SQLite")
        options = {}
        if url.database in (None, "", ":memory:"):
            options = {"poolclass": StaticPool, "connect_args": {"check_same_thread": False}}
        app.extensions["sqlite_engine"] = create_engine(url, **options)
        app.teardown_appcontext(self._close_session)

    @property
    def engine(self):
        return current_app.extensions["sqlite_engine"]

    @property
    def session(self):
        if "db_session" not in g:
            g.db_session = Session(self.engine)
        return g.db_session

    @staticmethod
    def _close_session(error):
        session = g.pop("db_session", None)
        if session is not None:
            session.close()

    def create_all(self):
        self.Model.metadata.create_all(self.engine)

    def drop_all(self):
        self.Model.metadata.drop_all(self.engine)


def enable_cors(app, resources, allow_headers, expose_headers):
    app.logger.warning("未安装 Flask-CORS，当前使用 Flask 跨域响应头")
    origins = resources[r"/api/.*"]["origins"]

    @app.after_request
    def cors_headers(response):
        origin = request.headers.get("Origin")
        if request.path.startswith("/api/") and origin and (origin in origins or "*" in origins):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Headers"] = ", ".join(allow_headers)
            response.headers["Access-Control-Expose-Headers"] = ", ".join(expose_headers)
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
            response.vary.add("Origin")
        return response
