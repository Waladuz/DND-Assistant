import os
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

if TYPE_CHECKING:
    from flask import Flask

ROOT = Path(__file__).resolve().parents[1]


def create_app(config: dict | None = None) -> "Flask":
    from uuid import uuid4

    from flask import Flask, g, jsonify, send_from_directory
    from sqlalchemy.exc import SQLAlchemyError
    from werkzeug.exceptions import HTTPException

    from .db import create_database
    from .errors import VttError
    from .map_stream import init_map_stream

    app = Flask(__name__, static_folder=None)
    app.config.from_mapping(
        VTT_DATABASE_URL=os.environ.get("VTT_DATABASE_URL", ""),
        VTT_ORIGIN=os.environ.get("VTT_ORIGIN", "http://127.0.0.1:8080"),
        VTT_WEB_ROOT=Path(os.environ.get("VTT_WEB_ROOT", str(ROOT / "web" / "dist"))),
        MAX_CONTENT_LENGTH=128 * 1024,
    )
    if config:
        app.config.update(config)
    origin = urlsplit(app.config["VTT_ORIGIN"])
    local_http = origin.scheme == "http" and origin.hostname in ("127.0.0.1", "localhost")
    if (
        not (local_http or origin.scheme == "https") or not origin.hostname or origin.path
        or origin.query or origin.fragment or origin.username or origin.password
        or app.config["VTT_ORIGIN"] != f"{origin.scheme}://{origin.netloc}"
    ):
        raise ValueError("VTT_ORIGIN muss eine HTTPS-Origin oder eine lokale HTTP-Origin ohne Pfad sein.")
    app.config["TRUSTED_HOSTS"] = [origin.hostname]
    app.config["VTT_SECURE_COOKIE"] = origin.scheme == "https"
    if not app.config["VTT_DATABASE_URL"]:
        raise ValueError("VTT_DATABASE_URL muss gesetzt sein.")
    app.extensions["vtt_sessions"] = create_database(app.config["VTT_DATABASE_URL"])

    from .api import api
    from .cli import commands

    app.register_blueprint(api)
    app.cli.add_command(commands)
    init_map_stream(app)
    websocket_origin = f"{'wss' if origin.scheme == 'https' else 'ws'}://{origin.netloc}"

    @app.before_request
    def request_id():
        g.request_id = str(uuid4())

    @app.after_request
    def set_headers(response):
        from flask import request

        response.headers["X-Request-ID"] = getattr(g, "request_id", str(uuid4()))
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
            f"img-src 'self'; connect-src 'self' {websocket_origin}; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        if app.config["VTT_SECURE_COOKIE"]:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        if not request.path.startswith("/assets/") or response.status_code >= 400:
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(VttError)
    def domain_error(error):
        result = {"code": error.code, "message": error.message}
        if error.details is not None:
            result["details"] = error.details
        response = jsonify(error=result)
        if error.status == 429:
            response.headers["Retry-After"] = str(error.details["retryAfter"])
        return response, error.status

    @app.errorhandler(HTTPException)
    def http_error(error):
        messages = {
            400: "Die Anfrage konnte nicht gelesen werden.",
            404: "Diese Seite ist nicht verfügbar.",
            405: "Diese Methode ist hier nicht erlaubt.",
            413: "Die Anfrage ist zu groß.",
        }
        return domain_error(VttError(error.code, f"http_{error.code}", messages.get(error.code, "Anfrage fehlgeschlagen.")))

    @app.errorhandler(SQLAlchemyError)
    def database_error(error):
        app.logger.error("Database failure (%s) request=%s", type(error).__name__, getattr(g, "request_id", "-"))
        return domain_error(VttError(503, "database_unavailable", "Die Datenbank ist gerade nicht verfügbar."))

    @app.errorhandler(Exception)
    def unexpected_error(error):
        if app.testing:
            raise error
        app.logger.error("Application failure (%s) request=%s", type(error).__name__, getattr(g, "request_id", "-"))
        return domain_error(VttError(500, "server_error", "Die Anfrage konnte nicht abgeschlossen werden."))

    @app.get("/")
    @app.get("/join")
    @app.get("/campaigns/<uuid:campaign_id>")
    @app.get("/campaigns/<uuid:campaign_id>/management")
    @app.get("/campaigns/<uuid:campaign_id>/journal")
    @app.get("/campaigns/<uuid:campaign_id>/dm")
    @app.get("/campaigns/<uuid:campaign_id>/encounters/<uuid:encounter_id>")
    @app.get("/campaigns/<uuid:campaign_id>/maps")
    @app.get("/campaigns/<uuid:campaign_id>/maps/<uuid:map_id>")
    @app.get("/campaigns/<uuid:campaign_id>/characters/<uuid:character_id>")
    def web_shell(**_):
        directory = Path(app.config["VTT_WEB_ROOT"])
        if not (directory / "index.html").is_file():
            return "Die Weboberfläche wurde noch nicht gebaut. Im Ordner web: npm run build.", 503
        return send_from_directory(directory, "index.html", conditional=False)

    @app.get("/assets/<path:filename>")
    def web_asset(filename: str):
        return send_from_directory(Path(app.config["VTT_WEB_ROOT"]) / "assets", filename, max_age=31536000)

    return app
