from flask import current_app, request
from flask_socketio import SocketIO, join_room

from .errors import VttError
from .identity import authenticate, valid_csrf
from .maps import access_map
from .models import Role
from .play import uuid_value

NAMESPACE = "/maps"


def room_name(map_id, dm: bool) -> str:
    return f"map:{map_id}:{'dm' if dm else 'shared'}"


def init_map_stream(app) -> None:
    socketio = SocketIO(
        app, async_mode="threading" if app.testing else "gevent", manage_session=False,
        cors_allowed_origins=[app.config["VTT_ORIGIN"]], transports=["websocket"], max_http_buffer_size=8192,
    )

    @socketio.on("connect", namespace=NAMESPACE)
    def subscribe_map(auth):
        from .api import cookie_token, database

        if request.headers.get("Origin") != current_app.config["VTT_ORIGIN"] or not isinstance(auth, dict):
            return False
        token = cookie_token()
        csrf = auth.get("csrf")
        try:
            campaign_id, map_id = uuid_value(auth.get("campaignId")), uuid_value(auth.get("mapId"))
            with database()() as db:
                user = authenticate(db, token)
                if user is None or not isinstance(csrf, str) or not valid_csrf(token, csrf):
                    return False
                _, role = access_map(db, campaign_id, map_id, user, lock_snapshot=True)
                join_room(room_name(map_id, role == Role.DM))
                join_room(f"map-permissions:{campaign_id}:{user.id}")
        except VttError:
            return False


def notify_map(map_id, shared: bool) -> None:
    socketio = current_app.extensions["socketio"]
    # Receivers fetch a fresh, authorized projection over HTTP.
    socketio.emit("map_changed", {}, to=room_name(map_id, True), namespace=NAMESPACE)
    if shared:
        socketio.emit("map_changed", {}, to=room_name(map_id, False), namespace=NAMESPACE)


def notify_map_access(campaign_id, user_id) -> None:
    current_app.extensions["socketio"].emit(
        "map_changed", {}, to=f"map-permissions:{campaign_id}:{user_id}", namespace=NAMESPACE,
    )
