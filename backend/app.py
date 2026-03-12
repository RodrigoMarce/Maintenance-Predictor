from flask import Flask
from flask_cors import CORS

from .config import get_config
from .db import init_db
from .routes_logs import logs_bp
from .routes_ai import ai_bp
from .routes_trends import trends_bp


def create_app() -> Flask:
    app = Flask(__name__)
    cfg = get_config()

    app.config.update(
        SQLALCHEMY_DATABASE_URI=cfg.database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )

    # Allow frontend dev server to call the API
    CORS(
        app,
        resources={r"/api/*": {"origins": ["http://127.0.0.1:5173", "http://localhost:5173", "http://192.168.1.172:5173"]}},
    )

    init_db(app)

    app.register_blueprint(logs_bp, url_prefix="/api/logs")
    app.register_blueprint(ai_bp, url_prefix="/api/ai")
    app.register_blueprint(trends_bp, url_prefix="/api/trends")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host="0.0.0.0", port=8000, debug=True)

