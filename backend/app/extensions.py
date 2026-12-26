"""缺少 Flask 扩展时，离线教学环境可以直接使用已有的 SQLAlchemy。"""

from sqlalchemy import event

try:
    from flask_sqlalchemy import SQLAlchemy
except ModuleNotFoundError as exc:
    if exc.name != "flask_sqlalchemy":
        raise
    from .offline import SQLiteDatabase as SQLAlchemy

try:
    from flask_cors import CORS
except ModuleNotFoundError as exc:
    if exc.name != "flask_cors":
        raise
    from .offline import enable_cors as CORS

db = SQLAlchemy()


def init_extensions(app):
    db.init_app(app)
    CORS(app, resources={r"/api/.*": {"origins": app.config["CORS_ORIGINS"]}},
         allow_headers=["Authorization", "Content-Type"], expose_headers=["Content-Disposition"])
    with app.app_context():
        if db.engine.dialect.name == "sqlite":
            event.listen(db.engine, "connect", _enable_foreign_keys)


def _enable_foreign_keys(connection, _):
    connection.execute("PRAGMA foreign_keys=ON")
