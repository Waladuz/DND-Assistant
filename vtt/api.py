from io import BytesIO
from uuid import UUID

from flask import Blueprint, current_app, jsonify, request, send_file
from sqlalchemy import select

from . import advancement, campaign_settings, campaigns, catalog, characters, dm, encounters, identity, journal, maps, play
from .errors import VttError, invalid, not_found
from .map_images import MAX_UPLOAD, decode_map, decode_portrait
from .map_stream import notify_map, notify_map_access
from .models import Campaign, Role
from .rulebooks import LEGACY, SRD_2024

api = Blueprint("api", __name__, url_prefix="/api/v1")
COOKIE_NAME = "vtt_session"


def database():
    return current_app.extensions["vtt_sessions"]


def cookie_token() -> str:
    return request.cookies.get(COOKIE_NAME, "")


def user_for(db, *, write: bool = False, required: bool = True, logout: bool = False):
    token = cookie_token()
    user = identity.authenticate(db, token, lock="exclusive" if logout else "shared" if write else None)
    if user is None and required:
        raise VttError(401, "signed_out", "Bitte melde dich an.")
    if user is not None and write and not identity.valid_csrf(token, request.headers.get("X-CSRF-Token", "")):
        raise VttError(403, "invalid_csrf", "Die Anfrage ist abgelaufen. Lade die Seite neu.")
    return user


def json_fields(*required: str, optional: tuple[str, ...] = ()) -> dict:
    if not request.is_json:
        raise VttError(415, "content_type", "Die Anfrage muss JSON enthalten.")
    data = request.get_json()
    if not isinstance(data, dict) or set(data).difference(required, optional) or not set(required).issubset(data):
        raise invalid("Die Anfrage enthält fehlende oder unbekannte Felder.")
    return data


def set_session_cookie(response, token: str):
    response.set_cookie(
        COOKIE_NAME, token, max_age=int(identity.SESSION_LIFETIME.total_seconds()),
        httponly=True, secure=current_app.config["VTT_SECURE_COOKIE"], samesite="Lax", path="/",
    )
    return response


@api.before_request
def enforce_origin():
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        if request.headers.get("Origin") != current_app.config["VTT_ORIGIN"]:
            raise VttError(403, "invalid_origin", "Die Herkunft dieser Anfrage ist nicht erlaubt.")


@api.get("/session")
def read_session():
    with database()() as db:
        user = user_for(db, required=False)
        return jsonify(identity.session_view(user, cookie_token()) if user else {"user": None})


@api.post("/session")
def sign_in():
    factory = database()
    identity.enforce_rate_limit(factory, f"login:{request.remote_addr}", 60)
    data = json_fields("username", "password")
    username = identity.validated_username(data["username"])
    password = identity.validated_password(data["password"], minimum=1)
    identity.enforce_rate_limit(factory, f"login-user:{username}", 10)
    with factory.begin() as db:
        user = identity.verify_credentials(db, username, password)
        identity.end_session(db, cookie_token())
        token = identity.start_session(db, user.id)
        result = identity.session_view(user, token)
    return set_session_cookie(jsonify(result), token)


@api.post("/session/logout")
def sign_out():
    with database().begin() as db:
        user_for(db, write=True, logout=True)
        identity.end_session(db, cookie_token())
    response = current_app.response_class(status=204)
    response.delete_cookie(
        COOKIE_NAME, path="/", httponly=True, secure=current_app.config["VTT_SECURE_COOKIE"], samesite="Lax",
    )
    return response


@api.post("/invitations/preview")
def preview_invitation():
    factory = database()
    identity.enforce_rate_limit(factory, f"invite-preview:{request.remote_addr}", 60)
    data = json_fields("token")
    with factory() as db:
        return jsonify(campaigns.preview_invitation(db, data["token"]))


@api.post("/invitations/accept")
def accept_invitation():
    factory = database()
    identity.enforce_rate_limit(factory, f"invite-accept:{request.remote_addr}", 30)
    fields = json_fields("token", optional=("username", "displayName", "password"))
    with factory.begin() as db:
        old_user = user_for(db, write=True, required=False)
        user, campaign_id = campaigns.accept_invitation(db, fields["token"], old_user, fields)
        token = cookie_token() if old_user else identity.start_session(db, user.id)
        result = {**identity.session_view(user, token), "campaignId": str(campaign_id)}
    response = jsonify(result)
    return response if old_user else set_session_cookie(response, token)


@api.get("/campaigns")
def list_campaigns():
    with database()() as db:
        user = user_for(db)
        return jsonify(campaigns.list_campaigns(db, user.id))


@api.get("/campaigns/<uuid:campaign_id>")
def show_campaign(campaign_id: UUID):
    with database()() as db:
        return jsonify(characters.campaign_details(db, campaign_id, user_for(db)))


@api.get("/campaigns/<uuid:campaign_id>/management")
def show_management(campaign_id: UUID):
    with database()() as db:
        return jsonify(campaigns.management_view(db, campaign_id, user_for(db)))


@api.post("/campaigns/<uuid:campaign_id>/invitations")
def create_invitation(campaign_id: UUID):
    with database().begin() as db:
        user = user_for(db, write=True)
        result = campaigns.create_invitation(db, campaign_id, user, json_fields("role")["role"])
    return jsonify(result), 201


@api.delete("/campaigns/<uuid:campaign_id>/invitations/<uuid:invitation_id>")
def revoke_invitation(campaign_id: UUID, invitation_id: UUID):
    with database().begin() as db:
        campaigns.revoke_invitation(db, campaign_id, user_for(db, write=True), invitation_id)
    return "", 204


@api.put("/campaigns/<uuid:campaign_id>/characters/<uuid:character_id>/access/<uuid:user_id>")
def set_character_access(campaign_id: UUID, character_id: UUID, user_id: UUID):
    with database().begin() as db:
        user = user_for(db, write=True)
        allowed = json_fields("allowed")["allowed"]
        if type(allowed) is not bool:
            raise invalid("Für die Freigabe wird ein Wahrheitswert benötigt.")
        campaigns.set_character_access(db, campaign_id, user, character_id, user_id, allowed)
    notify_map_access(campaign_id, user_id)
    return "", 204


@api.get("/campaigns/<uuid:campaign_id>/characters/<uuid:character_id>")
def show_character(campaign_id: UUID, character_id: UUID):
    with database()() as db:
        return jsonify(characters.character_sheet(db, campaign_id, character_id, user_for(db)))


@api.delete("/campaigns/<uuid:campaign_id>/characters/<uuid:character_id>")
def delete_character(campaign_id: UUID, character_id: UUID):
    with database().begin() as db:
        actor = user_for(db, write=True)
        data = json_fields("expectedRevision")
        revision = play.integer(data["expectedRevision"], 0, 2_147_483_647, "Revision")
        characters.delete_character(db, campaign_id, character_id, actor, revision)
    return "", 204


@api.post("/campaigns/<uuid:campaign_id>/characters/<uuid:character_id>/level-up/preview")
def preview_level_up(campaign_id: UUID, character_id: UUID):
    with database()() as db:
        actor = user_for(db, write=True)
        character, role = characters.accessible_character(db, campaign_id, character_id, actor, snapshot=True)
        if role != Role.DM and (role != Role.PLAYER or db.get(Campaign, campaign_id).ruleset_code != SRD_2024):
            raise VttError(403, "forbidden", "Für diese Figur steht dir keine Vorschau zur Verfügung.")
        if not character.active:
            raise VttError(409, "character_inactive", "Dieser Charakter ist deaktiviert.")
        data = json_fields("roll", "subclassCode", "expectedRevision", optional=("abilityIncreases",))
        dm.revision_check(character, play.integer(data["expectedRevision"], 0, 2_147_483_647, "Revision"))
        return jsonify(advancement.preview(db, character, data))


@api.patch("/campaigns/<uuid:campaign_id>/characters/<uuid:character_id>/hp")
def change_hp(campaign_id: UUID, character_id: UUID):
    with database().begin() as db:
        user = user_for(db, write=True)
        data = json_fields("current", "expectedRevision", "operationId")
        current_hp, revision = data["current"], data["expectedRevision"]
        if any(type(value) is not int or not 0 <= value <= 2_147_483_647 for value in (current_hp, revision)):
            raise invalid("Trefferpunkte und Revision müssen nichtnegative Ganzzahlen sein.")
        try:
            if not isinstance(data["operationId"], str):
                raise ValueError()
            operation_id = UUID(data["operationId"])
        except ValueError:
            raise invalid("Die Vorgangs-ID muss eine UUID sein.") from None
        result = characters.change_hp(db, campaign_id, character_id, user, current_hp, revision, operation_id)
        affected = maps.maps_for_character(db, campaign_id, character_id)
    for map_id, shared in affected:
        notify_map(map_id, shared)
    return jsonify(result)


@api.post("/campaigns/<uuid:campaign_id>/characters/<uuid:character_id>/actions")
def character_action(campaign_id: UUID, character_id: UUID):
    with database().begin() as db:
        actor = user_for(db, write=True)
        data = json_fields("action", "payload", "expectedRevision", "operationId")
        result = play.apply_action(
            db, campaign_id, character_id, actor, data["action"], data["payload"],
            play.integer(data["expectedRevision"], 0, 2_147_483_647, "Revision"), play.uuid_value(data["operationId"]),
        )
        affected = maps.maps_for_character(db, campaign_id, character_id) if data["action"] != "roll" else []
    for map_id, shared in affected:
        notify_map(map_id, shared)
    return jsonify(result)


@api.get("/campaigns/<uuid:campaign_id>/characters/<uuid:character_id>/catalog")
def search_catalog(campaign_id: UUID, character_id: UUID):
    with database()() as db:
        _, role = characters.accessible_character(db, campaign_id, character_id, user_for(db))
        if role == Role.SPECTATOR:
            raise VttError(403, "forbidden", "Der Gastzugriff erlaubt keinen Zugriff auf den Katalog.")
        model = catalog.CATALOG_MODELS.get(request.args.get("kind", "items"))
        if model is None:
            raise not_found()
        term = request.args.get("q", "").strip()
        if not 2 <= len(term) <= 80 or not term.isprintable():
            raise invalid("Gib einen Suchtext mit 2 bis 80 Zeichen ein.")
        records = db.scalars(select(model).where(catalog.catalog_scope(model, campaign_id, prefer_local=True),
                                                  model.name.icontains(term, autoescape=True))
                             .order_by(model.name, model.id).limit(30))
        return jsonify([catalog.catalog_view(record, campaign_id) for record in records])


@api.put("/campaigns/<uuid:campaign_id>/characters/<uuid:character_id>/item-requests/<uuid:request_id>")
def decide_request(campaign_id: UUID, character_id: UUID, request_id: UUID):
    with database().begin() as db:
        actor = user_for(db, write=True)
        play.handle_decision(db, campaign_id, character_id, request_id, actor,
                             play.boolean(json_fields("approved")["approved"]))
    return "", 204


@api.get("/campaigns/<uuid:campaign_id>/journal")
def show_journal(campaign_id: UUID):
    with database()() as db:
        return jsonify(journal.journal_view(db, campaign_id, user_for(db)))


@api.post("/campaigns/<uuid:campaign_id>/journal")
def add_topic(campaign_id: UUID):
    with database().begin() as db:
        actor = user_for(db, write=True)
        data = json_fields("id", "title", "kind", "visibility")
        topic = journal.create_topic(db, campaign_id, actor, play.uuid_value(data["id"]),
                                     data["title"], data["kind"], data["visibility"])
    return jsonify(topic), 201


@api.get("/campaigns/<uuid:campaign_id>/journal/<uuid:topic_id>")
def show_topic(campaign_id: UUID, topic_id: UUID):
    with database()() as db:
        return jsonify(journal.topic_details(db, campaign_id, topic_id, user_for(db)))


@api.post("/campaigns/<uuid:campaign_id>/journal/<uuid:topic_id>/entries")
def add_entry(campaign_id: UUID, topic_id: UUID):
    with database().begin() as db:
        actor = user_for(db, write=True)
        data = json_fields("id", "body")
        journal.add_entry(db, campaign_id, topic_id, actor, play.uuid_value(data["id"]), data["body"])
    return "", 204


@api.put("/campaigns/<uuid:campaign_id>/journal/<uuid:topic_id>/visibility")
def update_topic_visibility(campaign_id: UUID, topic_id: UUID):
    with database().begin() as db:
        actor = user_for(db, write=True)
        data = json_fields("visibility", "expectedRevision")
        topic = journal.set_visibility(db, campaign_id, topic_id, actor, data["visibility"],
                                       play.integer(data["expectedRevision"], 0, 2_147_483_647, "Revision"))
    return jsonify(topic)


@api.get("/rulesets")
def list_rulesets():
    with database()() as db:
        user_for(db)
        return jsonify(campaigns.list_rulesets(db))


@api.post("/campaigns")
def create_campaign():
    with database().begin() as db:
        actor = user_for(db, write=True)
        data = json_fields("id", "name", optional=("rulesetCode",))
        campaign = dm.create_campaign(db, actor, play.uuid_value(data["id"]), data["name"], data.get("rulesetCode", LEGACY))
    return jsonify(campaign), 201


@api.get("/campaigns/<uuid:campaign_id>/dm")
def show_dashboard(campaign_id: UUID):
    with database()() as db:
        return jsonify(dm.dashboard(db, campaign_id, user_for(db)))


@api.patch("/campaigns/<uuid:campaign_id>/dm")
def rename_campaign(campaign_id: UUID):
    with database().begin() as db:
        actor = user_for(db, write=True)
        data = json_fields("name", "expectedRevision")
        result = dm.rename_campaign(db, campaign_id, actor, data["name"],
                                    play.integer(data["expectedRevision"], 0, 2_147_483_647, "Revision"))
    return jsonify(result)


@api.post("/campaigns/<uuid:campaign_id>/dm/ruleset/preview")
def preview_campaign_ruleset(campaign_id: UUID):
    with database()() as db:
        actor = user_for(db, write=True)
        data = json_fields("rulesetCode", "expectedRevision")
        return jsonify(campaign_settings.preview_ruleset_change(
            db, campaign_id, actor, data["rulesetCode"], play.integer(data["expectedRevision"], 0, 2_147_483_647, "Revision"),
        ))


@api.put("/campaigns/<uuid:campaign_id>/dm/ruleset")
def change_campaign_ruleset(campaign_id: UUID):
    with database().begin() as db:
        actor = user_for(db, write=True)
        data = json_fields("rulesetCode", "expectedRevision", "characterRevisions")
        result = campaign_settings.change_ruleset(db, campaign_id, actor, data["rulesetCode"],
                                                  play.integer(data["expectedRevision"], 0, 2_147_483_647, "Revision"),
                                                  data["characterRevisions"])
    return jsonify(result)


@api.put("/campaigns/<uuid:campaign_id>/dm/catalog-share")
def share_campaign_catalog(campaign_id: UUID):
    with database().begin() as db:
        actor = user_for(db, write=True)
        data = json_fields("shared", "expectedRevision")
        result = campaign_settings.set_catalog_share(db, campaign_id, actor, play.boolean(data["shared"]),
                                                      play.integer(data["expectedRevision"], 0, 2_147_483_647, "Revision"))
    return jsonify(result)


@api.post("/campaigns/<uuid:campaign_id>/characters")
def create_character(campaign_id: UUID):
    with database().begin() as db:
        actor = user_for(db, write=True)
        data = json_fields("id", "name", "kind", "className", "species", "level", "hpMax", "armorClass", "abilities",
                           optional=("subclassCode", "initiative", "speed", "experience", "classSkills"))
        character_id = dm.create_character(db, campaign_id, actor, play.uuid_value(data["id"]), data)
    return jsonify(id=str(character_id)), 201


@api.get("/campaigns/<uuid:campaign_id>/dm/library/<kind>")
def show_library(campaign_id: UUID, kind: str):
    with database()() as db:
        return jsonify(dm.library_list(db, campaign_id, user_for(db), kind, request.args.get("q", "").strip()))


@api.get("/campaigns/<uuid:campaign_id>/dm/library/<kind>/<uuid:record_id>")
def show_library_record(campaign_id: UUID, kind: str, record_id: UUID):
    with database()() as db:
        actor = user_for(db)
        campaigns.require_membership(db, campaign_id, actor.id, dm=True)
        model = catalog.CATALOG_MODELS.get(kind)
        if model is not None:
            item = catalog.catalog_record(db, campaign_id, model, record_id)
        else:
            item = dm.get_library_record(db, campaign_id, kind, record_id)
        return jsonify(dm.library_view(db, kind, item, campaign_id))


LIBRARY_FIELDS = {
    "items": ("name", "category"),
    "spells": ("name", "level", "school", "castingTime", "range", "duration", "description"),
    "monsters": ("name", "hpMax", "armorClass", "dexterity", "speed", "experience", "notes", "actions"),
}
LIBRARY_OPTIONAL_FIELDS = {"spells": ("combatRule",), "monsters": ("saveOverrides",)}


@api.post("/campaigns/<uuid:campaign_id>/dm/library/<kind>")
@api.put("/campaigns/<uuid:campaign_id>/dm/library/<kind>/<uuid:record_id>")
def save_library_record(campaign_id: UUID, kind: str, record_id: UUID | None = None):
    with database().begin() as db:
        actor = user_for(db, write=True)
        fields = LIBRARY_FIELDS.get(kind)
        if fields is None:
            raise not_found()
        creating = record_id is None
        data = json_fields(*fields, "id" if creating else "expectedRevision", optional=LIBRARY_OPTIONAL_FIELDS.get(kind, ()))
        revision = None if creating else play.integer(data["expectedRevision"], 0, 2_147_483_647, "Revision")
        result = dm.save_library(db, campaign_id, actor, kind, play.uuid_value(data["id"]) if creating else record_id,
                                 data, revision)
    return jsonify(result), 201 if creating else 200


@api.post("/campaigns/<uuid:campaign_id>/encounters")
def create_encounter(campaign_id: UUID):
    with database().begin() as db:
        actor = user_for(db, write=True)
        data = json_fields("id", "name")
        result = encounters.create_encounter(db, campaign_id, actor, play.uuid_value(data["id"]), data["name"])
    return jsonify(result), 201


@api.get("/campaigns/<uuid:campaign_id>/encounters/<uuid:encounter_id>")
def show_encounter(campaign_id: UUID, encounter_id: UUID):
    with database()() as db:
        return jsonify(encounters.read_encounter(db, campaign_id, encounter_id, user_for(db)))


@api.post("/campaigns/<uuid:campaign_id>/encounters/<uuid:encounter_id>/commands")
def encounter_command(campaign_id: UUID, encounter_id: UUID):
    with database().begin() as db:
        actor = user_for(db, write=True)
        data = json_fields("operationId", "expectedRevision", "action", "payload")
        result = encounters.command(db, campaign_id, encounter_id, actor, play.uuid_value(data["operationId"]),
                                    play.integer(data["expectedRevision"], 0, 2_147_483_647, "Revision"),
                                    data["action"], data["payload"])
        affected = maps.maps_for_encounter(db, campaign_id, encounter_id)
    for map_id, shared in affected:
        notify_map(map_id, shared)
    return jsonify(result)


@api.get("/campaigns/<uuid:campaign_id>/maps")
def list_maps(campaign_id: UUID):
    with database()() as db:
        return jsonify(maps.list_maps(db, campaign_id, user_for(db)))


def uploaded_image(missing_message: str) -> bytes:
    request.max_content_length = MAX_UPLOAD + 16384
    request.max_form_memory_size = 100_000
    request.max_form_parts = 4
    if request.mimetype != "multipart/form-data" or "image" not in request.files:
        raise invalid(missing_message)
    return request.files["image"].stream.read(MAX_UPLOAD + 1)


@api.post("/campaigns/<uuid:campaign_id>/maps")
def upload_map(campaign_id: UUID):
    with database().begin() as db:
        user = user_for(db, write=True)
        campaigns.require_membership(db, campaign_id, user.id, dm=True)
        raster = decode_map(uploaded_image("Wähle ein Kartenbild aus."))
        encounter = request.form.get("encounterId")
        result = maps.upload_board(db, campaign_id, user, play.uuid_value(request.form.get("id")),
                                   request.form.get("name"), raster, play.uuid_value(encounter) if encounter else None)
    return jsonify(result), 201


@api.get("/campaigns/<uuid:campaign_id>/maps/<uuid:map_id>")
def show_map(campaign_id: UUID, map_id: UUID):
    with database()() as db:
        return jsonify(maps.read_map(db, campaign_id, map_id, user_for(db)))


@api.get("/campaigns/<uuid:campaign_id>/maps/<uuid:map_id>/image")
def map_image(campaign_id: UUID, map_id: UUID):
    with database()() as db:
        data = maps.read_map_image(db, campaign_id, map_id, user_for(db))
    return send_file(BytesIO(data), mimetype="image/webp", conditional=False)


@api.get("/campaigns/<uuid:campaign_id>/maps/<uuid:map_id>/fog")
def map_fog_overlay(campaign_id: UUID, map_id: UUID):
    with database()() as db:
        data = maps.read_fog_overlay(db, campaign_id, map_id, user_for(db))
    return send_file(BytesIO(data), mimetype="image/png", conditional=False)


@api.get("/campaigns/<uuid:campaign_id>/maps/<uuid:map_id>/portraits/<uuid:portrait_id>/<int:revision>")
def token_portrait(campaign_id: UUID, map_id: UUID, portrait_id: UUID, revision: int):
    with database()() as db:
        data = maps.read_token_portrait(db, campaign_id, map_id, user_for(db), portrait_id, revision)
    return send_file(BytesIO(data), mimetype="image/webp", conditional=False)


@api.put("/campaigns/<uuid:campaign_id>/maps/<uuid:map_id>/tokens/<uuid:token_id>/portrait")
def upload_token_portrait(campaign_id: UUID, map_id: UUID, token_id: UUID):
    with database().begin() as db:
        user = user_for(db, write=True)
        campaigns.require_membership(db, campaign_id, user.id, dm=True)
        raster = decode_portrait(uploaded_image("Wähle ein Tokenbild aus."))
        result, affected = maps.save_token_portrait(db, campaign_id, map_id, user, token_id, raster)
    for affected_id, published in affected:
        notify_map(affected_id, published)
    return jsonify(result)


@api.post("/campaigns/<uuid:campaign_id>/maps/<uuid:map_id>/commands")
def map_command(campaign_id: UUID, map_id: UUID):
    with database().begin() as db:
        user = user_for(db, write=True)
        data = json_fields("operationId", "expectedRevision", "action", "payload")
        result, affected = maps.command(db, campaign_id, map_id, user, play.uuid_value(data["operationId"]),
                                        play.integer(data["expectedRevision"], 0, 2_147_483_647, "Revision"),
                                        data["action"], data["payload"])
    for affected_id, shared in affected:
        notify_map(affected_id, shared)
    return jsonify(result)
