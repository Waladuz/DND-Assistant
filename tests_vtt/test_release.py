import json
import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from secrets import token_urlsafe
from threading import Barrier
from unittest.mock import patch
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.engine import make_url

from tests_vtt.fixtures import create_legacy_fixture
from vtt import ROOT, create_app
from vtt.db import create_database
from vtt.identity import create_user, digest, now
from vtt.legacy_import import activate_import
from vtt.legacy_snapshot import ImportFailure, fingerprint, read_snapshot
from vtt.models import (
    Campaign, CampaignRulesetChange, Character, CharacterSpell, CharacterStat, HpChange, ImportIssue, ImportRun,
    Invitation, ItemDefinition, LegacyRow, Membership, Role, SpellDefinition, User,
)

ORIGIN = "http://127.0.0.1:8080"


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_url = os.environ.get("VTT_TEST_DATABASE_URL")
        if not test_url:
            raise unittest.SkipTest("VTT_TEST_DATABASE_URL is required for PostgreSQL integration tests.")
        url = make_url(test_url)
        if url.host not in ("127.0.0.1", "localhost") or url.database != "vtt_check":
            raise ValueError("Integration tests need the dedicated local vtt_check database.")
        schema = "vtt_suite_" + uuid4().hex
        engine = create_database(test_url).kw["bind"]
        cls.addClassCleanup(engine.dispose)
        with engine.begin() as connection:
            connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')

        def drop_suite_schema():
            with engine.begin() as connection:
                connection.exec_driver_sql(f'DROP SCHEMA "{schema}" CASCADE')

        cls.addClassCleanup(drop_suite_schema)
        cls.database_url = url.update_query_dict({"options": f"-csearch_path={schema}"}).render_as_string(
            hide_password=False,
        )
        with patch.dict(os.environ, {"VTT_DATABASE_URL": cls.database_url}):
            command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
        cls.app = create_app({"TESTING": True, "VTT_DATABASE_URL": cls.database_url, "VTT_ORIGIN": ORIGIN})
        cls.factory = cls.app.extensions["vtt_sessions"]
        cls.addClassCleanup(cls.factory.kw["bind"].dispose)
        fixture_dir = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.fixture = Path(fixture_dir) / "legacy.sqlite"
        create_legacy_fixture(cls.fixture)

    def setUp(self):
        self.tag = uuid4().hex[:12]
        self.password = token_urlsafe(27)
        self.slug = f"test-{self.tag}"
        with self.factory.begin() as db:
            self.dm = create_user(db, f"dm-{self.tag}", "Test DM", self.password)
            self.campaign = Campaign(slug=self.slug, name="Test im Moor", ruleset_code="legacy")
            db.add(self.campaign)
            db.flush()
            db.add(Membership(campaign_id=self.campaign.id, user_id=self.dm.id, role=Role.DM))
            self.import_report = activate_import(db, read_snapshot(self.fixture), self.slug)
            db.flush()
            self.character = db.scalar(select(Character).where(
                Character.campaign_id == self.campaign.id, Character.name == "Ilyra Mooswacht",
            ))
        self.path = f"/campaigns/{self.campaign.id}"
        self.sheet = f"{self.path}/characters/{self.character.id}"
        self.dm_browser, self.dm_csrf = self.login(self.dm.username)

    def call(self, browser, method, path, *, csrf=None, origin=ORIGIN, **kwargs):
        headers = {"Origin": origin} if origin is not None else {}
        if csrf is not None:
            headers["X-CSRF-Token"] = csrf
        return browser.open("/api/v1" + path, base_url=ORIGIN, method=method, headers=headers, **kwargs)

    def login(self, username):
        browser = self.app.test_client()
        response = self.call(browser, "POST", "/session", json={"username": username, "password": self.password})
        self.assertEqual(response.status_code, 200)
        return browser, response.json["csrfToken"]

    def invite(self, role="PLAYER"):
        response = self.call(
            self.dm_browser, "POST", self.path + "/invitations", csrf=self.dm_csrf, json={"role": role},
        )
        self.assertEqual(response.status_code, 201)
        return response.json

    def redeem(self, token, prefix="player"):
        browser = self.app.test_client()
        response = self.call(browser, "POST", "/invitations/accept", json={
            "token": token, "username": f"{prefix}-{self.tag}", "displayName": "Test Figure", "password": self.password,
        })
        return browser, response

    def grant(self, user_id, allowed=True):
        response = self.call(
            self.dm_browser, "PUT", f"{self.sheet}/access/{user_id}", csrf=self.dm_csrf, json={"allowed": allowed},
        )
        self.assertEqual(response.status_code, 204)

    def action(self, browser, csrf, action, payload, revision, operation=None):
        return self.call(browser, "POST", self.sheet + "/actions", csrf=csrf, json={
            "action": action, "payload": payload, "expectedRevision": revision,
            "operationId": str(operation or uuid4()),
        })

    def test_dm_creates_a_player_character_and_edits_stats_atomically(self):
        player, joined = self.redeem(self.invite()["token"])
        player_csrf = joined.json["csrfToken"]
        create = {"id": str(uuid4()), "name": "Werteprobe", "kind": "pc", "className": "Fighter", "species": "Elf",
                  "level": 1, "hpMax": 14, "armorClass": 12, "initiative": 4, "speed": 35, "experience": 20,
                  "classSkills": ["athletics"],
                  "abilities": {code: 10 for code in ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")}}
        path = self.path + "/characters"
        self.assertEqual(self.call(player, "POST", path, csrf=player_csrf, json=create).status_code, 403)
        created = self.call(self.dm_browser, "POST", path, csrf=self.dm_csrf, json=create)
        self.assertEqual((created.status_code, created.json["id"]), (201, create["id"]))
        sheet_path = path + "/" + create["id"]
        original = self.call(self.dm_browser, "GET", sheet_path).json
        self.assertEqual((original["initiative"], original["speed"], original["experience"]), (4, 35, 20))
        self.assertEqual(original["skills"]["athletics"], 2)
        self.assertEqual(original["skills"]["acrobatics"], 0)
        self.assertEqual(original["savingThrows"]["constitution"], 2)
        self.assertEqual(self.call(player, "GET", sheet_path).status_code, 404)
        self.assertEqual(self.call(self.dm_browser, "PUT", f"{sheet_path}/access/{joined.json['user']['id']}",
                                   csrf=self.dm_csrf, json={"allowed": True}).status_code, 204)

        changes = {"hpMax": 10, "tempHp": 3, "baseAc": 16, "initiative": -1, "speed": 30, "experience": 55,
                   "abilities": {"strength": 16, "charisma": None}, "skills": {"athletics": 5},
                   "savingThrows": {"strength": 4}, "conditions": ["prone"]}
        op = str(uuid4())

        def save(data, revision=0, operation=op, browser=self.dm_browser, csrf=self.dm_csrf):
            return self.call(browser, "POST", sheet_path + "/actions", csrf=csrf, json={
                "action": "edit_stats", "payload": {"changes": data}, "expectedRevision": revision, "operationId": operation,
            })

        self.assertEqual(save(changes, browser=player, csrf=player_csrf).status_code, 403)
        self.assertEqual(save({**changes, "hpCurrent": 11}).status_code, 422)
        self.assertEqual(save({**changes, "skills": {"unknown_skill": 5}}).status_code, 422)
        self.assertEqual(self.call(self.dm_browser, "GET", sheet_path).json, original)
        saved = save(changes)
        self.assertEqual(saved.status_code, 200, saved.json)
        self.assertEqual(saved.json["changes"]["hpCurrent"], {"previous": 14, "current": 10})
        self.assertEqual(save(changes).json, saved.json)
        self.assertEqual(save({**changes, "tempHp": 5}).status_code, 409)
        self.assertEqual(save({"tempHp": 4}, operation=str(uuid4())).status_code, 409)

        updated = self.call(player, "GET", sheet_path).json
        self.assertEqual(updated["hp"], {"current": 10, "maximum": 10, "revision": 1})
        self.assertEqual(updated["abilities"]["strength"], {"score": 16, "modifier": 3})
        self.assertNotIn("charisma", updated["abilities"])
        self.assertEqual(updated["skills"]["athletics"], 5)
        self.assertEqual(updated["savingThrows"]["strength"], 4)
        self.assertEqual((updated["baseAc"], updated["initiative"], updated["speed"], updated["experience"]), (16, -1, 30, 55))
        self.assertEqual((updated["play"]["tempHp"], updated["play"]["conditions"]), (3, ["prone"]))
        self.assertEqual(len(updated["play"]["history"]), 1)
        self.assertIn("14/14 → 10/10", updated["play"]["history"][0]["summary"])
        change_origin = {"className": "wizard", "species": "Goliath", "classSkills": ["arcana"]}
        self.assertEqual(save({**change_origin, "classSkills": ["survival"]}, 1, str(uuid4())).status_code, 422)
        self.assertEqual(save(change_origin, 1, str(uuid4())).status_code, 200)
        adopted = self.call(player, "GET", sheet_path).json
        self.assertEqual((adopted["className"], adopted["species"]), ("Magier", "Goliath"))
        self.assertEqual((adopted["skills"]["arcana"], adopted["skills"]["athletics"]), (2, 5))
        self.assertEqual(adopted["savingThrows"]["wisdom"], 2)
        self.assertEqual(save({"skills": {"athletics": None}}, 2, str(uuid4())).status_code, 200)
        self.assertEqual(self.call(player, "GET", sheet_path).json["skills"]["athletics"], 3)
        self.assertEqual(self.call(player, "DELETE", sheet_path, csrf=player_csrf,
                                   json={"expectedRevision": 3}).status_code, 403)
        self.assertEqual(self.call(self.dm_browser, "DELETE", sheet_path, csrf=self.dm_csrf,
                                   json={"expectedRevision": 2}).status_code, 409)
        for _ in range(2):
            self.assertEqual(self.call(self.dm_browser, "DELETE", sheet_path, csrf=self.dm_csrf,
                                       json={"expectedRevision": 3}).status_code, 204)
        self.assertEqual(self.call(self.dm_browser, "GET", sheet_path).status_code, 404)

    def test_deactivated_character_hides_its_map_token_and_keeps_grants(self):
        path = self.combat_map()
        player, joined = self.redeem(self.invite()["token"])
        player_csrf = joined.json["csrfToken"]
        self.grant(joined.json["user"]["id"])
        added = self.map_action(path, "add_token", {"kind": "character", "subjectId": str(self.character.id)}, 0)
        self.assertEqual(added.status_code, 200, added.json)
        token = added.json["tokens"][0]
        settings = {"name": "Kampfprobe", "cellWidth": 40, "cellHeight": 40, "originX": 0, "originY": 0,
                    "gridVisible": True, "snap": True, "published": True}
        self.assertEqual(self.map_action(path, "settings", settings, 1).status_code, 200)
        self.assertTrue(self.call(player, "GET", path).json["tokens"][0]["canMove"])
        self.assertEqual(self.action(player, player_csrf, "set_active", {"active": False}, 0).status_code, 403)
        self.assertEqual(self.action(self.dm_browser, self.dm_csrf, "set_active", {"active": False}, 0).status_code, 200)
        self.assertEqual(self.call(player, "GET", self.sheet).status_code, 404)
        self.assertFalse(self.call(player, "GET", self.path).json["characters"])
        self.assertEqual(self.call(player, "GET", path).json["tokens"], [])
        self.assertEqual(self.map_action(path, "move", {"tokenId": token["id"], "x": 80, "y": 80}, 0,
                                         browser=player, csrf=player_csrf).status_code, 404)
        dm_token = self.call(self.dm_browser, "GET", path).json["tokens"][0]
        self.assertEqual((dm_token["active"], dm_token["canMove"]), (False, False))
        self.assertEqual(self.call(self.dm_browser, "DELETE", self.sheet, csrf=self.dm_csrf,
                                   json={"expectedRevision": 1}).json["error"]["code"], "character_in_use")
        self.assertEqual(self.action(self.dm_browser, self.dm_csrf, "set_active", {"active": True}, 1).status_code, 200)
        again = self.call(player, "GET", path).json["tokens"][0]
        self.assertEqual((again["id"], again["x"], again["y"], again["canMove"]), (token["id"], token["x"], token["y"], True))

    def combat_map(self, encounter_id=None):
        map_id = str(uuid4())
        image = BytesIO()
        Image.new("RGB", (240, 240), "black").save(image, format="PNG")
        image.seek(0)
        data = {"id": map_id, "name": "Kampfprobe", "image": (image, "test.png")}
        if encounter_id is not None:
            data["encounterId"] = encounter_id
        response = self.call(self.dm_browser, "POST", self.path + "/maps", csrf=self.dm_csrf, data=data)
        self.assertEqual(response.status_code, 201)
        return f"{self.path}/maps/{map_id}"

    def map_action(self, path, action, payload, revision, *, browser=None, csrf=None, operation=None):
        return self.call(browser or self.dm_browser, "POST", path + "/commands", csrf=csrf or self.dm_csrf, json={
            "action": action, "payload": payload, "expectedRevision": revision,
            "operationId": str(operation or uuid4()),
        })

    def test_map_initiative_manual_and_automatic_rolls_respect_fog_and_turns(self):
        path = self.combat_map()
        player, joined = self.redeem(self.invite()["token"])
        partner, partner_joined = self.redeem(self.invite()["token"], "partner")
        self.grant(joined.json["user"]["id"])
        with self.factory.begin() as db:
            db.get(Character, self.character.id).initiative = None
            db.get(CharacterStat, (self.character.id, "ability", "dexterity")).value = 14
            second = db.scalar(select(Character).where(Character.campaign_id == self.campaign.id,
                                                        Character.name == "Rowan Kieselgrund"))
            second.initiative = 3
            second_id = str(second.id)
        self.assertEqual(self.call(self.dm_browser, "PUT", f"{self.path}/characters/{second_id}/access/{partner_joined.json['user']['id']}",
                                   csrf=self.dm_csrf, json={"allowed": True}).status_code, 204)
        self.assertEqual(self.map_action(path, "prepare_combat", {}, 0).status_code, 422)
        monster = self.call(self.dm_browser, "GET", self.path + "/dm/library/monsters").json[0]
        for revision, (kind, subject) in enumerate((
            ("character", str(self.character.id)), ("character", second_id), ("monster", monster["id"]),
        )):
            self.assertEqual(self.map_action(path, "add_token", {"kind": kind, "subjectId": subject}, revision).status_code, 200)
        settings = {"name": "Initiativeprobe", "cellWidth": 40, "cellHeight": 40, "originX": 0, "originY": 0,
                    "gridVisible": True, "snap": True, "published": True}
        self.assertEqual(self.map_action(path, "settings", settings, 3).status_code, 200)
        self.assertEqual(self.map_action(path, "fog_settings", {"enabled": True}, 4).status_code, 200)
        prepared = self.map_action(path, "prepare_combat", {}, 5)
        self.assertEqual(prepared.status_code, 200, prepared.json)
        initiative = prepared.json["initiative"]
        hero, other, rival = initiative["participants"]
        encounter_path = f"{self.path}/encounters/{initiative['id']}"
        self.assertEqual(self.call(player, "GET", encounter_path).status_code, 403)
        own = self.call(player, "GET", path).json["initiative"]["participants"]
        self.assertEqual([entry["id"] for entry in own], [hero["id"]])
        self.assertTrue(own[0]["canRoll"])

        def player_roll(participant, roll, browser=player, token=joined.json["csrfToken"], operation=None):
            return self.map_action(path, "roll_initiative", {"participantId": participant["id"], "roll": roll},
                                   initiative["revision"], browser=browser, csrf=token, operation=operation)

        self.assertEqual(player_roll(other, 20).status_code, 404)
        self.assertEqual(player_roll(rival, 20).status_code, 404)
        self.assertEqual(player_roll(hero, 21).status_code, 422)
        operation = uuid4()
        manual = player_roll(hero, 12, operation=operation)
        self.assertEqual(manual.status_code, 200, manual.json)
        self.assertEqual(manual.json["initiative"]["participants"][0]["initiative"], 14)
        self.assertEqual(player_roll(hero, 12, operation=operation).json, manual.json)
        self.assertEqual(player_roll(hero, 20).status_code, 409)
        with patch("vtt.encounters.rules.roll_die", return_value=7) as die:
            rolled = player_roll(other, None, partner, partner_joined.json["csrfToken"])
        die.assert_called_once_with(20)
        self.assertEqual(rolled.status_code, 200, rolled.json)
        self.assertEqual(rolled.json["initiative"]["participants"][0]["initiative"], 10)

        current = self.call(self.dm_browser, "GET", path).json["initiative"]
        encounter = {"encounterId": current["id"]}
        self.assertEqual(self.map_action(path, "start_combat", encounter, initiative["revision"]).status_code, 409)
        with patch("vtt.encounters.rules.roll_die", return_value=20) as die:
            started = self.map_action(path, "start_combat", encounter, current["revision"])
        die.assert_called_once_with(20)
        self.assertEqual(started.status_code, 200, started.json)
        active = started.json["initiative"]
        self.assertEqual([entry["id"] for entry in active["participants"]], [rival["id"], hero["id"], other["id"]])
        self.assertEqual((active["round"], active["currentTurn"]), (1, rival["id"]))
        player_view = self.call(player, "GET", path).json["initiative"]
        self.assertIsNone(player_view["currentTurn"])
        self.assertEqual([entry["initiative"] for entry in player_view["participants"]], [14])
        self.assertEqual(self.map_action(path, "advance_combat", encounter, active["revision"],
                                         browser=player, csrf=joined.json["csrfToken"]).status_code, 403)
        advanced = self.map_action(path, "advance_combat", encounter, active["revision"])
        self.assertEqual(advanced.status_code, 200, advanced.json)
        self.assertEqual(self.call(player, "GET", path).json["initiative"]["currentTurn"], hero["id"])
        linked = self.call(self.dm_browser, "GET", encounter_path).json
        self.assertEqual(linked["currentTurn"], hero["id"])

    def test_map_fog_masks_pixels_tokens_portraits_and_actions(self):
        path = self.combat_map()
        player, joined = self.redeem(self.invite()["token"])
        observer, _ = self.redeem(self.invite()["token"], "observer")
        self.grant(joined.json["user"]["id"])
        csrf = joined.json["csrfToken"]
        monster = self.call(self.dm_browser, "GET", self.path + "/dm/library/monsters").json[0]
        added = self.map_action(path, "add_token", {"kind": "character", "subjectId": str(self.character.id)}, 0)
        hero = added.json["tokens"][0]
        added = self.map_action(path, "add_token", {"kind": "monster", "subjectId": monster["id"]}, 1)
        rival = next(token for token in added.json["tokens"] if token["kind"] == "monster")
        portrait = BytesIO()
        Image.new("RGB", (40, 40), "red").save(portrait, format="PNG")
        portrait.seek(0)
        uploaded = self.call(self.dm_browser, "PUT", f"{path}/tokens/{rival['id']}/portrait", csrf=self.dm_csrf,
                             data={"image": (portrait, "test.png")})
        self.assertEqual(uploaded.status_code, 200)
        portrait_path = next(token["portraitPath"] for token in uploaded.json["tokens"] if token["id"] == rival["id"])
        settings = {"name": "Nebelprobe", "cellWidth": 40, "cellHeight": 40, "originX": 10, "originY": 5,
                    "gridVisible": True, "snap": True, "published": True}
        public = self.map_action(path, "settings", settings, uploaded.json["revision"]).json
        old_image = self.call(player, "GET", path).json["imagePath"]
        raw = self.call(self.dm_browser, "GET", public["imagePath"]).data
        self.assertEqual(self.call(player, "GET", old_image).data, raw)
        self.assertEqual(self.call(player, "GET", portrait_path).status_code, 200)

        enabled = self.map_action(path, "fog_settings", {"enabled": True}, public["revision"])
        self.assertEqual(enabled.status_code, 200)
        manual = self.map_action(path, "fog_radius", {"radius": 0}, enabled.json["revision"])
        self.assertEqual(manual.status_code, 200)
        scene = manual.json
        overlay_path = scene["fog"]["overlayPath"]
        self.assertEqual(self.call(self.dm_browser, "GET", scene["imagePath"]).data, raw)
        self.assertEqual(self.call(self.dm_browser, "GET", overlay_path).content_type, "image/png")
        self.assertEqual(self.call(player, "GET", overlay_path).status_code, 404)
        self.assertEqual(self.call(player, "GET", portrait_path).status_code, 404)
        view = self.call(player, "GET", path).json
        self.assertEqual(view["fog"], {"enabled": True, "revealRadius": 0})
        self.assertEqual([token["id"] for token in view["tokens"]], [hero["id"]])
        self.assertEqual(self.call(observer, "GET", path).json["tokens"], [])
        masked = self.call(player, "GET", old_image)
        self.assertEqual(masked.headers["Cache-Control"], "no-store")
        with Image.open(BytesIO(masked.data)) as image:
            self.assertEqual(image.getcolors(), [(240 * 240, (18, 23, 29))])
        self.assertEqual(self.call(observer, "GET", path + "/image").data, masked.data)

        def attack(attacker, target, profile="unarmed", **extra):
            return {"tokenId": attacker["id"], "targetId": target["id"], "profileId": profile,
                    "profileRevision": 0, **extra}

        revision = scene["revision"]
        self.assertEqual(self.map_action(path, "fog_settings", {"enabled": False}, revision,
                                         browser=player, csrf=csrf).status_code, 403)
        self.assertEqual(self.map_action(path, "attack", attack(hero, rival), revision,
                                         browser=player, csrf=csrf).status_code, 404)
        self.assertEqual(self.map_action(path, "move", {"tokenId": hero["id"], "x": 70, "y": 20}, hero["revision"],
                                         browser=player, csrf=csrf).status_code, 422)
        hit = self.map_action(path, "attack", attack(rival, hero, "free", manualDamage=1), revision)
        self.assertEqual(hit.status_code, 200, hit.json)
        player_history = self.call(player, "GET", self.sheet).json["play"]["history"][0]["summary"]
        self.assertTrue(player_history.startswith("Angriff aus dem Nebel"))
        self.assertNotIn(rival["name"], player_history)
        self.assertIn(rival["name"], self.call(self.dm_browser, "GET", self.sheet).json["play"]["history"][0]["summary"])

        # Reverse drag across two cells on a shifted grid. Stored pixels stay in place when the grid changes.
        area = {"x0": 110, "y0": 43, "x1": 60, "y1": 20, "revealed": True}
        revision = hit.json["revision"]
        self.assertEqual(self.map_action(path, "fog_area", {**area, "x0": 240}, revision).status_code, 422)
        operation = uuid4()
        opened = self.map_action(path, "fog_area", area, revision, operation=operation)
        self.assertEqual(opened.status_code, 200)
        self.assertEqual(self.map_action(path, "fog_area", area, revision, operation=operation).json, opened.json)
        self.assertEqual(self.map_action(path, "fog_area", area, revision).status_code, 409)
        view = self.call(player, "GET", path).json
        self.assertNotEqual(view["imagePath"], old_image)
        self.assertEqual({token["id"] for token in view["tokens"]}, {hero["id"], rival["id"]})
        self.assertEqual(self.call(player, "GET", portrait_path).status_code, 200)
        self.assertEqual([token["id"] for token in self.call(observer, "GET", path).json["tokens"]], [rival["id"]])

        def pixels(browser, endpoint):
            response = self.call(browser, "GET", endpoint)
            self.assertEqual(response.status_code, 200)
            with Image.open(BytesIO(response.data)) as image:
                return [image.getpixel(point) for point in ((49, 5), (50, 5), (129, 44), (130, 44), (129, 45))]

        fog, cleared = (18, 23, 29), (0, 0, 0)
        visible_pixels = [fog, cleared, cleared, fog, fog]
        self.assertEqual(pixels(player, view["imagePath"]), visible_pixels)
        self.assertEqual([color[3] for color in pixels(self.dm_browser, opened.json["fog"]["overlayPath"])], [165, 0, 0, 165, 165])
        moved = self.map_action(path, "move", {"tokenId": hero["id"], "x": 109, "y": 43}, hero["revision"],
                                browser=player, csrf=csrf)
        self.assertEqual(moved.status_code, 200)
        moved_hero = next(token for token in moved.json["tokens"] if token["id"] == hero["id"])
        self.assertEqual((moved_hero["x"], moved_hero["y"]), (110, 25))
        self.assertEqual(moved.json["imagePath"], view["imagePath"])

        grid = self.map_action(path, "settings", {**settings, "originX": 0}, moved.json["revision"])
        self.assertEqual(grid.status_code, 200)
        self.assertEqual(pixels(player, view["imagePath"]), visible_pixels)
        reset = self.map_action(path, "fog_reset", {}, grid.json["revision"])
        self.assertEqual(reset.status_code, 200)
        self.assertEqual(self.call(player, "GET", portrait_path).status_code, 404)
        self.assertEqual(pixels(player, view["imagePath"]), [fog] * 5)
        disabled = self.map_action(path, "fog_settings", {"enabled": False}, reset.json["revision"])
        self.assertEqual(disabled.status_code, 200)
        self.assertEqual(self.call(player, "GET", path + "/image").data, raw)

    def test_player_movement_reveals_and_persists_shared_fog(self):
        path = self.combat_map()
        player, joined = self.redeem(self.invite()["token"])
        self.grant(joined.json["user"]["id"])
        observer, observing = self.redeem(self.invite()["token"], "observer")
        csrf = joined.json["csrfToken"]
        monster = self.call(self.dm_browser, "GET", self.path + "/dm/library/monsters").json[0]
        added = self.map_action(path, "add_token", {"kind": "character", "subjectId": str(self.character.id)}, 0)
        hero = added.json["tokens"][0]
        added = self.map_action(path, "add_token", {"kind": "monster", "subjectId": monster["id"]}, 1)
        rival = next(token for token in added.json["tokens"] if token["kind"] == "monster")
        settings = {"name": "Entdeckung", "cellWidth": 40, "cellHeight": 40, "originX": 10, "originY": 5,
                    "gridVisible": True, "snap": True, "published": True}
        published = self.map_action(path, "settings", settings, 2).json
        enabled = self.map_action(path, "fog_settings", {"enabled": True}, published["revision"]).json
        self.assertEqual(enabled["fog"]["revealRadius"], 2)
        initial = self.call(player, "GET", path).json

        def move(token, x, y, **kwargs):
            return self.map_action(path, "move", {"tokenId": token["id"], "x": x, "y": y}, token["revision"], **kwargs)

        ignored = move(rival, 190, 185)
        self.assertEqual(ignored.status_code, 200)
        self.assertEqual(self.call(observer, "GET", path).json["tokens"], [])
        self.assertEqual(self.call(observer, "GET", path).json["imagePath"], initial["imagePath"])
        self.assertEqual(self.map_action(path, "fog_radius", {"radius": 9}, ignored.json["revision"]).status_code, 422)
        self.assertEqual(self.map_action(path, "fog_radius", {"radius": 1}, ignored.json["revision"],
                                         browser=player, csrf=csrf).status_code, 403)
        self.assertEqual(move(hero, 190, 185, browser=player, csrf=csrf).status_code, 422)
        self.assertEqual(move(hero, 70, 25, browser=observer, csrf=observing.json["csrfToken"]).status_code, 404)

        operation = uuid4()
        first = move(hero, 59, 23, browser=player, csrf=csrf, operation=operation)
        self.assertEqual(first.status_code, 200, first.json)
        self.assertEqual(first.json["revision"], ignored.json["revision"] + 1)
        self.assertNotEqual(first.json["imagePath"], initial["imagePath"])
        self.assertEqual(move(hero, 59, 23, browser=player, csrf=csrf, operation=operation).json, first.json)
        discovered = self.call(observer, "GET", path).json
        moved_hero = discovered["tokens"][0]
        self.assertEqual((moved_hero["id"], moved_hero["x"], moved_hero["y"]), (hero["id"], 70, 25))
        self.assertEqual(discovered["imagePath"], first.json["imagePath"])

        def pixels(view, *points):
            picture = self.call(observer, "GET", view["imagePath"])
            self.assertEqual(picture.status_code, 200)
            with Image.open(BytesIO(picture.data)) as rendered:
                return [rendered.getpixel(point) for point in points]

        cleared, covered = (0, 0, 0), (18, 23, 29)
        self.assertEqual(pixels(discovered, (0, 0), (169, 124), (170, 124), (169, 125)),
                         [cleared, cleared, covered, covered])
        self.assertEqual(move(hero, 110, 25, browser=player, csrf=csrf).status_code, 409)
        second = move(moved_hero, 150, 105, browser=player, csrf=csrf)
        self.assertEqual(second.status_code, 200)
        self.assertEqual({token["id"] for token in second.json["tokens"]}, {hero["id"], rival["id"]})
        self.assertEqual(pixels(second.json, (0, 0), (190, 185), (230, 230)), [cleared, cleared, covered])

        moved_hero = next(token for token in second.json["tokens"] if token["id"] == hero["id"])
        adjusted = self.map_action(path, "fog_radius", {"radius": 1}, second.json["revision"])
        self.assertEqual(adjusted.status_code, 200)
        self.assertEqual(self.call(observer, "GET", path).json["imagePath"], second.json["imagePath"])
        dragged_by_dm = move(moved_hero, 230, 225)
        self.assertEqual(dragged_by_dm.status_code, 200)
        last_view = self.call(observer, "GET", path).json
        self.assertEqual(last_view["fog"]["revealRadius"], 1)
        self.assertEqual(pixels(last_view, (0, 0), (230, 230), (160, 230)), [cleared, cleared, covered])

    def test_map_attacks_validate_target_range_and_equipment_and_are_idempotent(self):
        path = self.combat_map()
        player, joined = self.redeem(self.invite()["token"])
        csrf = joined.json["csrfToken"]
        user_id = joined.json["user"]["id"]
        guest, guest_joined = self.redeem(self.invite("SPECTATOR")["token"], "guest")
        monster = self.call(self.dm_browser, "GET", self.path + "/dm/library/monsters").json[0]
        for revision, (kind, subject) in enumerate((
            ("character", str(self.character.id)), ("monster", monster["id"]), ("monster", monster["id"]),
        )):
            response = self.map_action(path, "add_token", {"kind": kind, "subjectId": subject}, revision)
            self.assertEqual(response.status_code, 200)
        hero = next(token for token in response.json["tokens"] if token["kind"] == "character")
        first, second = sorted((token for token in response.json["tokens"] if token["kind"] == "monster"),
                               key=lambda token: token["x"])
        sheet = self.call(self.dm_browser, "GET", self.sheet).json
        weapon = next(item for item in sheet["items"] if item["category"] == "weapon")
        profile = {"tokenId": hero["id"], "profileId": None, "profileRevision": None, "kind": "weapon",
                   "name": "Stabhieb", "attackBonus": 13, "damage": "1d4+1", "rangeCells": 1,
                   "itemId": weapon["itemId"], "spellId": None}
        saved = self.map_action(path, "save_attack_profile", profile, 3)
        self.assertEqual(saved.status_code, 200, saved.json)
        attack = next(option for token in saved.json["tokens"] for option in token["attacks"] if option["id"] != "unarmed")
        inputs = {"tokenId": hero["id"], "targetId": first["id"], "profileId": attack["id"], "profileRevision": 0}
        as_player = {"browser": player, "csrf": csrf}
        settings = {"name": "Kampfprobe", "cellWidth": 40, "cellHeight": 40, "originX": 0, "originY": 0,
                    "gridVisible": True, "snap": True, "published": True}
        self.assertEqual(self.map_action(path, "settings", settings, 4).status_code, 200)
        self.assertEqual(self.map_action(path, "attack", inputs, 5, **as_player).status_code, 403)
        self.grant(user_id)
        self.assertEqual(self.map_action(path, "attack", inputs, 5, browser=guest,
                                         csrf=guest_joined.json["csrfToken"]).status_code, 403)
        self.assertEqual(self.map_action(path, "save_attack_profile", profile, 5, **as_player).status_code, 403)
        self.assertEqual(self.map_action(path, "attack", {**inputs, "tokenId": first["id"]}, 5, **as_player).status_code, 403)
        self.assertEqual(self.map_action(path, "attack", {**inputs, "targetId": hero["id"]}, 5, **as_player).status_code, 403)
        self.assertEqual(self.map_action(path, "attack", {**inputs, "damage": 9999}, 5, **as_player).status_code, 422)
        self.assertEqual(self.map_action(path, "attack", {**inputs, "targetId": second["id"]}, 5, **as_player).status_code, 422)
        self.assertEqual(self.map_action(path, "attack", {**inputs, "targetId": str(uuid4())}, 5, **as_player).status_code, 404)

        with patch("vtt.rules.roll_die", return_value=1) as die:
            miss = self.map_action(path, "attack", inputs, 5, **as_player)
        self.assertEqual(miss.status_code, 200, miss.json)
        self.assertEqual(miss.json["attack"]["outcome"], "miss")
        self.assertIsNone(miss.json["attack"]["damage"])
        die.assert_called_once_with(20)

        operation = uuid4()
        barrier = Barrier(2)
        session_cookie = player.get_cookie("vtt_session", domain="127.0.0.1")

        def attack_from_tab(_):
            tab = self.app.test_client()
            tab.set_cookie("vtt_session", session_cookie.value, domain="127.0.0.1")
            barrier.wait(timeout=5)
            return self.map_action(path, "attack", inputs, 6, browser=tab, csrf=csrf, operation=operation)

        with patch("vtt.rules.roll_die", side_effect=[20, 2, 3]) as die, ThreadPoolExecutor(max_workers=2) as pool:
            hits = list(pool.map(attack_from_tab, range(2)))
        self.assertEqual([hit.status_code for hit in hits], [200, 200])
        self.assertEqual(die.call_count, 3)
        self.assertEqual(hits[0].json, hits[1].json)
        receipt = hits[0].json["attack"]
        self.assertEqual(receipt["outcome"], "critical")
        self.assertEqual(receipt["damage"], {"expression": "1d4+1", "rolls": [2, 3], "modifier": 1, "total": 6})
        self.assertNotIn("armorClass", receipt)
        self.assertIsNone(next(token for token in hits[0].json["tokens"] if token["id"] == first["id"])["hp"])
        state = self.call(self.dm_browser, "GET", path).json
        health = {token["id"]: token["hp"]["current"] for token in state["tokens"]}
        self.assertEqual(health[first["id"]], max(0, first["hp"]["current"] - 6))
        self.assertEqual(health[second["id"]], second["hp"]["current"])
        self.assertEqual(self.map_action(path, "attack", {**inputs, "targetId": second["id"]}, 6,
                                         operation=operation, **as_player).status_code, 409)

        self.assertEqual(self.action(player, csrf, "unequip", {"stackId": weapon["id"], "quantity": 1},
                                     sheet["hp"]["revision"]).status_code, 200)
        self.assertEqual(self.map_action(path, "set_token_hp", {"tokenId": first["id"], "current": 3}, 7).status_code, 200)
        self.assertEqual(self.map_action(path, "attack", inputs, 8, **as_player).status_code, 422)
        self.grant(user_id, allowed=False)
        self.assertEqual(self.map_action(path, "attack", inputs, 6, operation=operation, **as_player).status_code, 403)
        spell = {**profile, "kind": "spell", "name": sheet["spells"][0]["name"], "itemId": None,
                 "damage": "9", "rangeCells": 3, "spellId": sheet["spells"][0]["id"]}
        self.assertEqual(self.map_action(path, "save_attack_profile", {**spell, "spellId": str(uuid4())}, 8).status_code, 422)
        saved = self.map_action(path, "save_attack_profile", spell, 8)
        self.assertEqual(saved.status_code, 200, saved.json)
        spell_id = next(option["id"] for token in saved.json["tokens"] for option in token["attacks"] if option["kind"] == "spell")
        self.grant(user_id)
        with patch("vtt.rules.roll_die", return_value=15):
            spell_hit = self.map_action(path, "attack", {**inputs, "profileId": spell_id}, 9, **as_player)
        self.assertEqual(spell_hit.status_code, 200, spell_hit.json)
        self.assertTrue(spell_hit.json["attack"]["targetDefeated"])

    def test_dm_map_attack_updates_character_sheet_and_shared_encounter_health(self):
        monster = self.call(self.dm_browser, "GET", self.path + "/dm/library/monsters").json[0]
        encounter_id = str(uuid4())
        encounter_path = f"{self.path}/encounters/{encounter_id}"
        self.assertEqual(self.call(self.dm_browser, "POST", self.path + "/encounters", csrf=self.dm_csrf,
                                   json={"id": encounter_id, "name": "Kampf im Moor"}).status_code, 201)

        def encounter_action(action, payload, revision):
            return self.call(self.dm_browser, "POST", encounter_path + "/commands", csrf=self.dm_csrf, json={
                "action": action, "payload": payload, "expectedRevision": revision, "operationId": str(uuid4()),
            })

        for revision, (kind, subject, quantity) in enumerate((
            ("character", str(self.character.id), 1), ("monster", monster["id"], 2),
        )):
            response = encounter_action("add", {"kind": kind, "subjectId": subject, "quantity": quantity}, revision)
            self.assertEqual(response.status_code, 200)
        self.assertEqual(self.action(self.dm_browser, self.dm_csrf, "temp_hp", {"value": 4}, 0).status_code, 200)
        path = self.combat_map(encounter_id)
        replica = self.combat_map(encounter_id)
        state = self.call(self.dm_browser, "GET", path).json
        attacker, other_monster = [token for token in state["tokens"] if token["kind"] == "monster"]
        hero = next(token for token in state["tokens"] if token["kind"] == "character")
        profile = {"tokenId": attacker["id"], "profileId": None, "profileRevision": None, "kind": "ability",
                   "name": "Hieb", "attackBonus": 5, "damage": "6", "rangeCells": 2, "itemId": None, "spellId": None}
        saved = self.map_action(path, "save_attack_profile", profile, 0)
        self.assertEqual(saved.status_code, 200, saved.json)
        action_id = next(token["attacks"][0]["id"] for token in saved.json["tokens"] if token["id"] == attacker["id"])
        inputs = {"tokenId": attacker["id"], "profileId": action_id, "profileRevision": 0, "targetId": hero["id"]}
        with patch("vtt.rules.roll_die", return_value=8):
            hit = self.map_action(path, "attack", inputs, 1)
        self.assertEqual(hit.status_code, 200, hit.json)
        self.assertEqual(hit.json["attack"]["hpLost"], 2)
        self.assertEqual(hit.json["attack"]["tempHpLost"], 4)
        sheet = self.call(self.dm_browser, "GET", self.sheet).json
        self.assertEqual(sheet["hp"]["current"], 10)
        self.assertEqual(sheet["play"]["tempHp"], 0)
        self.assertIn("Hieb", sheet["play"]["history"][0]["summary"])

        with patch("vtt.rules.roll_die", return_value=20):
            hit = self.map_action(path, "attack", {**inputs, "targetId": other_monster["id"]}, 2)
        self.assertEqual(hit.status_code, 200, hit.json)
        self.assertEqual(hit.json["attack"]["damage"]["rolls"], [])
        self.assertEqual(hit.json["attack"]["damage"]["total"], 6)
        tracker = self.call(self.dm_browser, "GET", encounter_path).json
        self.assertEqual(tracker["revision"], 3)
        target = next(participant for participant in tracker["participants"] if participant["name"] == other_monster["name"])
        expected = max(0, other_monster["hp"]["current"] - 6)
        self.assertEqual(target["hpCurrent"], expected)
        self.assertEqual(next(p["hpCurrent"] for p in tracker["participants"] if p["name"] == attacker["name"]),
                         attacker["hp"]["current"])
        other_tokens = self.call(self.dm_browser, "GET", replica).json["tokens"]
        self.assertEqual(next(token["hp"]["current"] for token in other_tokens if token["name"] == target["name"]), expected)
        self.assertEqual(encounter_action("remove", {"participantId": target["id"]}, 3).status_code, 200)
        state = self.call(self.dm_browser, "GET", path).json
        self.assertEqual(next(token["hp"]["current"] for token in state["tokens"] if token["id"] == other_monster["id"]), expected)
        replica_state = self.call(self.dm_browser, "GET", replica).json
        self.assertEqual(next(token["hp"]["current"] for token in replica_state["tokens"] if token["name"] == target["name"]), expected)
        replica_attacker = next(token for token in replica_state["tokens"] if token["name"] == attacker["name"])
        edited = self.map_action(replica, "save_attack_profile", {
            **profile, "tokenId": replica_attacker["id"], "profileId": action_id, "profileRevision": 0, "rangeCells": 3,
        }, replica_state["revision"])
        self.assertEqual(edited.status_code, 200)
        with patch("vtt.rules.roll_die") as die:
            stale = self.map_action(path, "attack", inputs, state["revision"])
        self.assertEqual(stale.status_code, 409)
        die.assert_not_called()

    def test_map_uses_imported_equipment_spell_options_and_validates_manual_damage(self):
        with self.factory.begin() as db:
            hero = db.get(Character, self.character.id)
            hero.level = 6
            db.add(CharacterStat(character_id=hero.id, kind="ability", code="wisdom", value=16))
            for name, effect, attack in (("Fire Bolt", "Fire", "Ranged"), ("Testschutz", "Buff", None)):
                spell = SpellDefinition(id=uuid4(), campaign_id=self.campaign.id, name=name, level=0,
                                        range_text="120 ft", combat_data={"effect": effect, "attack": attack})
                db.add(spell)
                db.flush()
                db.add(CharacterSpell(campaign_id=self.campaign.id, character_id=hero.id, spell_id=spell.id))
        path = self.combat_map()
        player, joined = self.redeem(self.invite()["token"])
        self.grant(joined.json["user"]["id"])
        as_player = {"browser": player, "csrf": joined.json["csrfToken"]}
        monster = self.call(self.dm_browser, "GET", self.path + "/dm/library/monsters").json[0]
        for revision, (kind, subject) in enumerate((("character", str(self.character.id)), ("monster", monster["id"]))):
            self.assertEqual(self.map_action(path, "add_token", {"kind": kind, "subjectId": subject}, revision).status_code, 200)
        settings = {"name": "Kampfprobe", "cellWidth": 40, "cellHeight": 40, "originX": 0, "originY": 0,
                    "gridVisible": True, "snap": True, "published": True}
        self.assertEqual(self.map_action(path, "settings", settings, 2).status_code, 200)
        state = self.call(player, "GET", path).json
        hero = next(token for token in state["tokens"] if token["kind"] == "character")
        target = next(token for token in state["tokens"] if token["kind"] == "monster")
        choices = {option["name"]: option for option in hero["attacks"]}
        self.assertEqual((choices["Wanderstab"]["attackBonus"], choices["Wanderstab"]["damage"]), (2, "1d6-1"))
        self.assertEqual((choices["Fire Bolt"]["attackBonus"], choices["Fire Bolt"]["damage"]), (6, "2d10"))
        self.assertEqual(choices["Funkenspur"]["mode"], "manual")
        self.assertEqual(choices["Testschutz"]["mode"], "effect")
        self.assertNotIn("Freier Angriff", choices)
        self.assertFalse(target["attacks"])
        dm_state = self.call(self.dm_browser, "GET", path).json
        dm_monster = next(token for token in dm_state["tokens"] if token["id"] == target["id"])
        self.assertEqual({option["name"] for option in dm_monster["attacks"]}, {"Hieb", "Freier Angriff"})

        payload = {"tokenId": hero["id"], "targetId": target["id"], "profileRevision": choices["Wanderstab"]["revision"]}
        for profile, fields in (
            ("free", {"manualDamage": 4}),
            (choices["Wanderstab"]["id"], {"bonusDamage": -1}),
            (choices["Wanderstab"]["id"], {"manualDamage": 4}),
            (choices["Testschutz"]["id"], {"manualDamage": 4}),
        ):
            refused = self.map_action(path, "attack", {**payload, "profileId": profile, **fields}, 3, **as_player)
            self.assertEqual(refused.status_code, 422, refused.json)
        rolled = {**payload, "profileId": choices["Wanderstab"]["id"], "bonusDamage": 3}
        with patch("vtt.rules.roll_die", return_value=1):
            miss = self.map_action(path, "attack", rolled, 3, **as_player)
        self.assertEqual(miss.json["attack"]["outcome"], "miss")
        self.assertIsNone(miss.json["attack"]["damage"])
        op = uuid4()
        with patch("vtt.rules.roll_die", side_effect=[20, 2, 2]):
            hit = self.map_action(path, "attack", rolled, 4, operation=op, **as_player)
        self.assertEqual(hit.json["attack"]["damage"]["total"], 6)
        self.assertEqual(hit.json["attack"]["damage"]["bonus"], 3)
        self.assertEqual(self.map_action(path, "attack", rolled, 4, operation=op, **as_player).json["attack"], hit.json["attack"])

        direct = {"tokenId": target["id"], "targetId": hero["id"], "profileRevision": 0, "profileId": "free"}
        with patch("vtt.rules.roll_die") as die:
            recorded = self.map_action(path, "attack", {**direct, "manualDamage": 2}, 5)
        die.assert_not_called()
        self.assertEqual(recorded.status_code, 200, recorded.json)
        self.assertEqual(recorded.json["attack"]["outcome"], "manual")
        self.assertIsNone(recorded.json["attack"]["hitRoll"])
        self.assertEqual(self.call(self.dm_browser, "GET", self.sheet).json["hp"]["current"], 10)
        with patch("vtt.rules.roll_die", return_value=8):
            rolled_manual = self.map_action(path, "attack", {**direct, "manualRoll": {"attackBonus": 6, "damage": "2"}}, 6)
        self.assertEqual(rolled_manual.status_code, 200, rolled_manual.json)
        self.assertEqual(rolled_manual.json["attack"]["hitRoll"]["total"], 14)
        self.assertEqual(self.call(self.dm_browser, "GET", self.sheet).json["hp"]["current"], 8)

    def test_map_spells_spend_slots_once_and_resolve_saving_throws(self):
        with self.factory.begin() as db:
            hero = db.get(Character, self.character.id)
            hero.level = 3
            hero.class_name = "Cleric"
            db.merge(CharacterStat(character_id=hero.id, kind="ability", code="wisdom", value=16))
            for name, level, reach in (("Guiding Bolt", 1, 120), ("Hellish Rebuke", 1, 60), ("Sacred Flame", 0, 60)):
                spell = SpellDefinition(id=uuid4(), campaign_id=self.campaign.id, name=name, level=level,
                                        range_text=f"{reach} ft")
                db.add(spell)
                db.flush()
                db.add(CharacterSpell(campaign_id=self.campaign.id, character_id=hero.id, spell_id=spell.id))
        self.assertEqual(self.action(self.dm_browser, self.dm_csrf, "slot_override", {"limits": [1, 1] + [0] * 7}, 0).status_code, 200)
        monster = self.call(self.dm_browser, "POST", self.path + "/dm/library/monsters", csrf=self.dm_csrf, json={
            "id": str(uuid4()), "name": "Zauberprobe", "hpMax": 40, "armorClass": 12, "dexterity": 12,
            "speed": 30, "experience": 0, "notes": "", "actions": [],
        })
        self.assertEqual(monster.status_code, 201)
        path = self.combat_map()
        for revision, (kind, subject) in enumerate((("character", str(self.character.id)), ("monster", monster.json["id"]))):
            self.assertEqual(self.map_action(path, "add_token", {"kind": kind, "subjectId": subject}, revision).status_code, 200)
        settings = {"name": "Zauberprobe", "cellWidth": 40, "cellHeight": 40, "originX": 0, "originY": 0,
                    "gridVisible": True, "snap": True, "published": True}
        self.assertEqual(self.map_action(path, "settings", settings, 2).status_code, 200)
        player, joined = self.redeem(self.invite()["token"])
        self.grant(joined.json["user"]["id"])
        csrf = joined.json["csrfToken"]

        def cast_input(name, **options):
            view = self.call(player, "GET", path).json
            caster = next(token for token in view["tokens"] if token["kind"] == "character")
            target = next(token for token in view["tokens"] if token["kind"] == "monster")
            profile = next(option for option in caster["attacks"] if option["name"] == name)
            return {"tokenId": caster["id"], "targetId": target["id"], "profileId": profile["id"],
                    "profileRevision": profile["revision"], **options}, view["revision"]

        def cast(payload, revision, operation=None):
            return self.map_action(path, "attack", payload, revision, browser=player, csrf=csrf, operation=operation)

        def available_slots():
            sheet = self.call(player, "GET", self.sheet).json
            return [slot["remaining"] for slot in sheet["play"]["slots"][:2]]

        bolt, revision = cast_input("Guiding Bolt", slotLevel=1)
        operation = uuid4()
        with patch("vtt.rules.roll_die", return_value=1) as die:
            missed = cast(bolt, revision, operation)
            replay = cast(bolt, revision, operation)
        die.assert_called_once_with(20)
        self.assertEqual(missed.status_code, 200, missed.json)
        self.assertEqual(missed.json["attack"]["outcome"], "miss")
        self.assertEqual(missed.json["attack"]["spellSlot"], {"level": 1, "remaining": 0})
        self.assertEqual(replay.json["attack"], missed.json["attack"])
        self.assertEqual(available_slots(), [0, 1])
        spent, revision = cast_input("Guiding Bolt", slotLevel=1)
        self.assertEqual(cast(spent, revision).status_code, 422)
        self.assertEqual(cast({**spent, "slotLevel": None}, revision).status_code, 403)

        rebuke, revision = cast_input("Hellish Rebuke", slotLevel=2, bonusDamage=2)
        self.assertEqual(cast({**rebuke, "saveBonus": -20}, revision).status_code, 403)
        self.assertEqual(available_slots(), [0, 1])
        with patch("vtt.rules.roll_die", side_effect=[13, 3, 4, 4]):
            saved = cast(rebuke, revision)
        self.assertEqual(saved.status_code, 200, saved.json)
        receipt = saved.json["attack"]
        self.assertEqual(receipt["outcome"], "saved")
        self.assertEqual(receipt["savingThrow"], {"ability": "dexterity", "dc": 13, "halfOnSuccess": True})
        self.assertEqual((receipt["damage"]["expression"], receipt["damage"]["beforeSave"], receipt["damage"]["total"]), ("3d10", 13, 6))
        self.assertEqual(receipt["spellSlot"], {"level": 2, "remaining": 0})
        self.assertEqual(available_slots(), [0, 0])
        target = next(token for token in self.call(self.dm_browser, "GET", path).json["tokens"] if token["id"] == rebuke["targetId"])
        self.assertEqual(target["hp"]["current"], 34)
        self.assertIn("Zauberplatz Grad 2 verbraucht", self.call(player, "GET", self.sheet).json["play"]["history"][0]["summary"])

        flame, revision = cast_input("Sacred Flame")
        with patch("vtt.rules.roll_die", return_value=10) as die:
            avoided = self.map_action(path, "attack", {**flame, "saveBonus": 4}, revision)
        die.assert_called_once_with(20)
        self.assertEqual(avoided.status_code, 200, avoided.json)
        receipt = avoided.json["attack"]
        self.assertEqual(receipt["savingThrow"]["roll"], {"die": 10, "bonus": 4, "total": 14})
        self.assertIsNone(receipt["damage"])
        self.assertNotIn("spellSlot", receipt)
        self.assertEqual(available_slots(), [0, 0])

    def test_2024_spell_rules_and_dm_saving_throw_profiles(self):
        spells = {}
        with self.factory.begin() as db:
            hero = db.get(Character, self.character.id)
            hero.level, hero.class_name = 5, "Cleric"
            db.merge(CharacterStat(character_id=hero.id, kind="ability", code="wisdom", value=16))
            for name, level, reach in (("Poison Spray", 0, "10 ft"), ("Inflict Wounds", 1, "Touch")):
                spell = SpellDefinition(id=uuid4(), campaign_id=self.campaign.id, name=name, level=level,
                                        range_text=reach, combat_data={"effect": "Poison"})
                db.add(spell)
                db.flush()
                spells[name] = spell.id
                db.add(CharacterSpell(campaign_id=self.campaign.id, character_id=hero.id, spell_id=spell.id))
        path = self.combat_map()
        monster = self.call(self.dm_browser, "GET", self.path + "/dm/library/monsters").json[0]
        for revision, (kind, subject) in enumerate((("character", str(self.character.id)), ("monster", monster["id"]))):
            added = self.map_action(path, "add_token", {"kind": kind, "subjectId": subject}, revision)
            self.assertEqual(added.status_code, 200, added.json)

        def attack_input(name):
            state = self.call(self.dm_browser, "GET", path).json
            actor = next(token for token in state["tokens"] if token["kind"] == "character")
            target = next(token for token in state["tokens"] if token["kind"] == "monster")
            profile = next(option for option in actor["attacks"] if option["name"] == name)
            return profile, {"tokenId": actor["id"], "targetId": target["id"], "profileId": profile["id"],
                             "profileRevision": profile["revision"]}, state["revision"]

        self.assertEqual(attack_input("Poison Spray")[0]["mode"], "manual")
        with self.factory.begin() as db:
            db.get(Campaign, self.campaign.id).ruleset_code = "srd-5.2.1"
        spray, spray_input, revision = attack_input("Poison Spray")
        self.assertEqual((spray["mode"], spray["attackBonus"], spray["damage"], spray["rangeCells"]), ("roll", 6, "2d12", 6))

        spell_path = self.path + f"/dm/library/spells/{spells['Poison Spray']}"
        record = self.call(self.dm_browser, "GET", spell_path).json
        self.assertEqual(record["combatPreset"]["damage"], "1d12")
        edit = {key: record[key] for key in ("name", "level", "school", "castingTime", "range", "duration", "description")}
        override = {"resolution": "save", "damage": "1d4", "rangeCells": 6, "saveAbility": "wisdom", "scaleCantrip": True}
        update = self.call(self.dm_browser, "PUT", spell_path, csrf=self.dm_csrf, json={
            **edit, "expectedRevision": record["revision"], "combatRule": {**override, "damage": "20d4"},
        })
        self.assertEqual(update.status_code, 422)
        configured = self.call(self.dm_browser, "PUT", spell_path, csrf=self.dm_csrf, json={
            **edit, "expectedRevision": record["revision"], "combatRule": override,
        })
        self.assertEqual(configured.status_code, 200, configured.json)
        self.assertEqual(attack_input("Poison Spray")[0]["savingThrow"]["ability"], "wisdom")
        with patch("vtt.rules.roll_die") as die:
            self.assertEqual(self.map_action(path, "attack", spray_input, revision).status_code, 409)
        die.assert_not_called()
        reset = self.call(self.dm_browser, "PUT", spell_path, csrf=self.dm_csrf, json={
            **edit, "expectedRevision": configured.json["revision"], "combatRule": None,
        })
        self.assertEqual(reset.status_code, 200, reset.json)
        self.assertEqual(attack_input("Poison Spray")[0]["damage"], "2d12")
        with self.factory() as db:
            self.assertEqual(db.get(SpellDefinition, spells["Poison Spray"]).combat_data, {"effect": "Poison"})

        monster_path = self.path + f"/dm/library/monsters/{monster['id']}"
        record = self.call(self.dm_browser, "GET", monster_path).json
        self.assertEqual(record["baseSavingThrows"], {"constitution": 2, "wisdom": -1})
        _, wounds, revision = attack_input("Inflict Wounds")
        with patch("vtt.rules.roll_die", side_effect=[12, 5, 4, 4]):
            hit = self.map_action(path, "attack", {**wounds, "slotLevel": 2}, revision)
        self.assertEqual(hit.status_code, 200, hit.json)
        receipt = hit.json["attack"]
        self.assertEqual(receipt["savingThrow"]["roll"], {"die": 12, "bonus": 2, "total": 14})
        self.assertEqual((receipt["outcome"], receipt["damage"]["expression"], receipt["damage"]["total"]), ("saved", "3d10", 6))
        self.assertEqual(receipt["spellSlot"]["level"], 2)

        edit = {key: record[key] for key in ("name", "hpMax", "armorClass", "dexterity", "speed", "experience", "notes", "actions")}
        edited = self.call(self.dm_browser, "PUT", monster_path, csrf=self.dm_csrf, json={
            **edit, "expectedRevision": record["revision"], "saveOverrides": {"wisdom": 4},
        })
        self.assertEqual(edited.status_code, 200, edited.json)
        ability = {"tokenId": spray_input["tokenId"], "profileId": None, "profileRevision": None,
                   "kind": "ability", "name": "Kraftprobe", "rangeCells": 1, "attackBonus": 0, "damage": "5",
                   "itemId": None, "spellId": None, "saveAbility": "wisdom", "saveDc": 14, "halfOnSuccess": True}
        saved = self.map_action(path, "save_attack_profile", ability, hit.json["revision"])
        self.assertEqual(saved.status_code, 200, saved.json)
        _, force, revision = attack_input("Kraftprobe")
        with patch("vtt.rules.roll_die", return_value=10) as die:
            used = self.map_action(path, "attack", force, revision)
        die.assert_called_once_with(20)
        self.assertEqual(used.status_code, 200, used.json)
        self.assertEqual(used.json["attack"]["damage"]["total"], 2)
        self.assertEqual(used.json["attack"]["savingThrow"]["roll"]["bonus"], 4)
        self.assertNotIn("spellSlot", used.json["attack"])

    def test_play_actions_persist_resources_and_audit(self):
        player, joined = self.redeem(self.invite()["token"])
        csrf = joined.json["csrfToken"]
        self.grant(joined.json["user"]["id"])
        self.assertEqual(self.action(player, csrf, "slot_override", {"limits": [0] * 9}, 0).status_code, 403)
        first_id = uuid4()
        first = self.action(player, csrf, "temp_hp", {"value": 4}, 0, first_id)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(self.action(player, csrf, "temp_hp", {"value": 4}, 0, first_id).json, first.json)
        self.assertEqual(self.action(player, csrf, "damage", {"quantity": 6}, 0).status_code, 409)
        self.assertEqual(self.action(player, csrf, "damage", {"quantity": 6}, 1).json["absorbed"], 4)
        self.assertEqual(self.action(player, csrf, "spend_slot", {"level": 1}, 2).json["remaining"], 2)
        self.assertEqual(self.action(player, csrf, "condition", {"condition": "poisoned", "enabled": True}, 3).status_code, 200)
        with patch("vtt.rules.roll_die", return_value=3):
            self.assertEqual(self.action(player, csrf, "roll", {"expression": "2d6+1"}, 4).json["total"], 7)
            self.assertEqual(self.action(player, csrf, "short_rest", {"dice": 1}, 5).json["current"], 15)
        sheet = self.call(player, "GET", self.sheet).json
        self.assertEqual(sheet["play"]["conditions"], ["poisoned"])
        self.assertEqual(sheet["play"]["hitDice"]["remaining"], 3)
        self.assertEqual(sheet["play"]["slots"][0]["remaining"], 2)
        self.assertEqual(len(sheet["play"]["history"]), 6)
        self.assertEqual(self.action(player, csrf, "long_rest", {}, 6).json["current"], 20)
        sheet = self.call(player, "GET", self.sheet).json
        self.assertEqual(sheet["play"]["slots"][0]["remaining"], 3)
        self.assertEqual(sheet["play"]["hitDice"]["remaining"], 4)
        self.assertEqual(sheet["play"]["conditions"], ["poisoned"])
        self.assertEqual(self.action(self.dm_browser, self.dm_csrf, "slot_override", {"limits": None}, 7).status_code, 200)
        self.assertIsNone(self.call(player, "GET", self.sheet).json["slotOverride"])

    def test_versioned_campaign_level_up_and_undo(self):
        with self.factory.begin() as db:
            db.get(User, self.dm.id).is_admin = True
        rulesets = self.call(self.dm_browser, "GET", "/rulesets").json
        self.assertEqual({row["code"] for row in rulesets}, {"legacy", "srd-5.1", "srd-5.2.1"})
        campaign_id = str(uuid4())
        campaign = {"id": campaign_id, "name": "Regelprobe 2024", "rulesetCode": "srd-5.2.1"}
        created = self.call(self.dm_browser, "POST", "/campaigns", csrf=self.dm_csrf, json=campaign)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json["ruleset"], "srd-5.2.1")
        conflict = self.call(self.dm_browser, "POST", "/campaigns", csrf=self.dm_csrf,
                             json={**campaign, "rulesetCode": "srd-5.1"})
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(self.call(self.dm_browser, "GET", self.path).json["campaign"]["ruleset"], "legacy")

        path = f"/campaigns/{campaign_id}"
        character_id = str(uuid4())
        abilities = dict(strength=8, dexterity=14, constitution=14, intelligence=16, wisdom=10, charisma=10)
        created = self.call(self.dm_browser, "POST", f"{path}/characters", csrf=self.dm_csrf, json={
            "id": character_id, "name": "Regelmagier", "kind": "pc", "className": "wizard", "species": "",
            "level": 2, "hpMax": 12, "armorClass": 12, "abilities": abilities,
        })
        self.assertEqual(created.status_code, 201)
        sheet_uri = f"{path}/characters/{character_id}"
        choices = {"roll": None, "subclassCode": "evocation"}

        def action(name, payload, revision, request_id=None, browser=None, csrf=None):
            return self.call(browser or self.dm_browser, "POST", f"{sheet_uri}/actions", csrf=csrf or self.dm_csrf, json={
                "action": name, "payload": payload, "expectedRevision": revision, "operationId": str(request_id or uuid4()),
            })

        invitation = self.call(self.dm_browser, "POST", f"{path}/invitations", csrf=self.dm_csrf, json={"role": "PLAYER"})
        player, joined = self.redeem(invitation.json["token"])
        user_id, player_csrf = joined.json["user"]["id"], joined.json["csrfToken"]
        preview_uri = f"{sheet_uri}/level-up/preview"
        self.assertEqual(self.call(player, "POST", preview_uri, csrf=player_csrf,
                                   json={**choices, "expectedRevision": 0}).status_code, 404)
        self.assertEqual(self.call(self.dm_browser, "PUT", f"{sheet_uri}/access/{user_id}", csrf=self.dm_csrf,
                                   json={"allowed": True}).status_code, 204)
        self.assertEqual(action("level_up", choices, 0, browser=player, csrf=player_csrf).status_code, 403)
        self.assertEqual(action("level_up", {**choices, "subclassCode": "champion"}, 0).status_code, 422)
        preview = self.call(self.dm_browser, "POST", preview_uri, csrf=self.dm_csrf, json={**choices, "expectedRevision": 0})
        self.assertEqual(preview.status_code, 200)
        plan = preview.json
        self.assertEqual((plan["before"]["level"], plan["after"]["level"], plan["hpGain"]), (2, 3, 6))
        self.assertEqual(plan["after"]["slots"][:2], [4, 2])
        self.assertIn("Wirksame Zaubertricks", {feature["name"] for feature in plan["newFeatures"]})
        alternative = self.call(player, "POST", preview_uri, csrf=player_csrf,
                                json={**choices, "subclassCode": "bladesinger", "expectedRevision": 0})
        self.assertEqual(alternative.status_code, 200)
        self.assertIn("Klingengesang", {feature["name"] for feature in alternative.json["newFeatures"]})
        options = self.call(player, "GET", sheet_uri).json["advancement"]
        self.assertFalse(options["canApply"])
        self.assertEqual({option["code"] for option in options["subclassOptions"]}, {"evocation", "bladesinger"})
        self.assertEqual(self.call(self.dm_browser, "GET", sheet_uri).json["hp"]["revision"], 0)

        operation = uuid4()
        applied = action("level_up", choices, 0, operation)
        self.assertEqual(applied.status_code, 200)
        self.assertEqual(applied.json["after"], plan["after"])
        self.assertEqual(applied.json["newFeatures"], plan["newFeatures"])
        self.assertEqual(action("level_up", choices, 0, operation).json, applied.json)
        self.assertEqual(action("level_up", choices, 0).status_code, 409)
        sheet = self.call(player, "GET", sheet_uri).json
        self.assertEqual((sheet["level"], sheet["hp"]["maximum"], sheet["hp"]["current"]), (3, 18, 12))
        self.assertEqual(sheet["subclass"]["code"], "evocation")
        self.assertTrue(sheet["advancement"]["abilityImprovement"])
        self.assertIsNone(sheet["advancement"]["undoLevel"])
        self.assertIn("Wirksame Zaubertricks", {feature["name"] for feature in sheet["features"]})
        self.assertNotIn("Klingengesang", {feature["name"] for feature in sheet["features"]})
        self.assertEqual(action("undo_level_up", {}, 1, browser=player, csrf=player_csrf).status_code, 403)

        undone = action("undo_level_up", {}, 1)
        self.assertEqual(undone.status_code, 200)
        self.assertEqual(undone.json["after"], plan["before"])
        sheet = self.call(self.dm_browser, "GET", sheet_uri).json
        self.assertEqual((sheet["level"], sheet["hp"]["maximum"], sheet["subclass"]), (2, 12, None))
        self.assertFalse(any(feature["source"] == "subclass" for feature in sheet["features"]))
        self.assertEqual(action("short_rest", {"dice": 2}, 2).status_code, 200)
        self.assertEqual(action("long_rest", {}, 3).json["recoveredDice"], 2)
        self.assertEqual(action("level_up", choices, 4).status_code, 200)
        self.assertEqual(action("temp_hp", {"value": 4}, 5).status_code, 200)
        self.assertEqual(action("undo_level_up", {}, 6).status_code, 409)
        self.assertEqual(action("damage", {"quantity": 20}, 6).status_code, 200)
        self.assertEqual(action("short_rest", {"dice": 0}, 7).status_code, 422)

        paladin_id = str(uuid4())
        paladin = self.call(self.dm_browser, "POST", f"{path}/characters", csrf=self.dm_csrf, json={
            "id": paladin_id, "name": "Regelpaladin", "kind": "pc", "className": "paladin", "species": "",
            "level": 1, "hpMax": 12, "armorClass": 12, "abilities": abilities,
        })
        self.assertEqual(paladin.status_code, 201)
        paladin_actions = f"{path}/characters/{paladin_id}/actions"
        override = self.call(self.dm_browser, "POST", paladin_actions, csrf=self.dm_csrf, json={
            "action": "slot_override", "payload": {"limits": [3] + [0] * 8}, "expectedRevision": 0,
            "operationId": str(uuid4()),
        })
        self.assertEqual(override.status_code, 200)
        reset = self.call(self.dm_browser, "POST", paladin_actions, csrf=self.dm_csrf, json={
            "action": "slot_override", "payload": {"limits": None}, "expectedRevision": 1, "operationId": str(uuid4()),
        })
        self.assertEqual(reset.json["current"], [2] + [0] * 8)

    def test_2024_ability_improvement_is_validated_applied_and_undone(self):
        with self.factory.begin() as db:
            db.get(Campaign, self.campaign.id).ruleset_code = "srd-5.2.1"
        fighter_id = str(uuid4())
        uri = f"{self.path}/characters/{fighter_id}"
        created = self.call(self.dm_browser, "POST", self.path + "/characters", csrf=self.dm_csrf, json={
            "id": fighter_id, "name": "Regelkämpfer", "kind": "pc", "className": "fighter", "subclassCode": "battle-master",
            "species": "", "level": 3, "hpMax": 28, "armorClass": 12,
            "abilities": dict(strength=19, dexterity=15, constitution=14, intelligence=10, wisdom=10, charisma=10),
        })
        self.assertEqual(created.status_code, 201)
        original = self.call(self.dm_browser, "GET", uri).json
        self.assertEqual(original["subclass"]["code"], "battle-master")
        self.assertTrue(any(feature["source"] == "subclass" for feature in original["features"]))

        def choices(increases):
            return {"roll": None, "subclassCode": None, "abilityIncreases": increases}

        def preview(increases, revision=0):
            return self.call(self.dm_browser, "POST", uri + "/level-up/preview", csrf=self.dm_csrf,
                             json={**choices(increases), "expectedRevision": revision})

        def action(name, payload, revision):
            return self.call(self.dm_browser, "POST", uri + "/actions", csrf=self.dm_csrf, json={
                "action": name, "payload": payload, "expectedRevision": revision, "operationId": str(uuid4()),
            })

        for invalid in ({"strength": 2}, {"constitution": 1}, {"constitution": True, "dexterity": 1}, {"armorClass": 2}):
            self.assertEqual(preview(invalid).status_code, 422)
            self.assertEqual(action("level_up", choices(invalid), 0).status_code, 422)
        pair = preview({"strength": 1, "dexterity": 1})
        self.assertEqual(pair.status_code, 200)
        self.assertEqual([change["after"] for change in pair.json["abilityChanges"]], [20, 16])
        self.assertEqual(self.call(self.dm_browser, "GET", uri).json, original)

        increases = {"constitution": 2}
        plan = preview(increases).json
        self.assertEqual((plan["baseHp"], plan["constitutionModifier"], plan["retroactiveHp"], plan["hpGain"]), (6, 3, 3, 12))
        applied = action("level_up", choices(increases), 0)
        self.assertEqual(applied.status_code, 200)
        self.assertEqual(applied.json["after"], plan["after"])
        updated = self.call(self.dm_browser, "GET", uri).json
        self.assertEqual(updated["hp"], {"current": 28, "maximum": 40, "revision": 1})
        self.assertEqual(updated["abilities"]["constitution"], {"score": 16, "modifier": 3})
        self.assertEqual(updated["savingThrows"]["constitution"], 5)
        self.assertEqual(preview(increases, 1).status_code, 422)

        undone = action("undo_level_up", {}, 1)
        self.assertEqual(undone.status_code, 200)
        restored = self.call(self.dm_browser, "GET", uri).json
        self.assertEqual(restored["hp"], {"current": 28, "maximum": 28, "revision": 2})
        for field in ("level", "abilities", "savingThrows", "features", "subclass"):
            self.assertEqual(restored[field], original[field])

    def test_existing_campaign_ruleset_switch_requires_fresh_character_preview(self):
        paladin_id = str(uuid4())
        abilities = dict(strength=14, dexterity=10, constitution=14, intelligence=10, wisdom=10, charisma=14)
        created = self.call(self.dm_browser, "POST", f"{self.path}/characters", csrf=self.dm_csrf, json={
            "id": paladin_id, "name": "Testpaladin", "kind": "pc", "className": "Paladin", "species": "",
            "level": 1, "hpMax": 12, "armorClass": 12, "abilities": abilities,
        })
        self.assertEqual(created.status_code, 201)
        ruleset = f"{self.path}/dm/ruleset"
        target = {"rulesetCode": "srd-5.2.1", "expectedRevision": 0}

        def preview():
            return self.call(self.dm_browser, "POST", ruleset + "/preview", csrf=self.dm_csrf, json=target)

        def switch(plan):
            return self.call(self.dm_browser, "PUT", ruleset, csrf=self.dm_csrf,
                             json={**target, "characterRevisions": plan["characterRevisions"]})

        player, joined = self.redeem(self.invite()["token"])
        self.grant(joined.json["user"]["id"])
        self.assertEqual(self.call(player, "POST", ruleset + "/preview", csrf=joined.json["csrfToken"], json=target).status_code, 403)
        first = preview()
        self.assertEqual(first.status_code, 200)
        effect = next(item for item in first.json["effects"] if item["id"] == paladin_id)
        self.assertEqual(effect["slots"], [{"level": 1, "previous": 0, "next": 2}])
        self.assertEqual(self.action(self.dm_browser, self.dm_csrf, "temp_hp", {"value": 3}, 0).status_code, 200)
        self.assertEqual(switch(first.json).status_code, 409)
        self.assertEqual(self.call(self.dm_browser, "GET", self.path).json["campaign"]["ruleset"], "legacy")

        fresh = preview().json
        changed = switch(fresh)
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(changed.json["ruleset"], "srd-5.2.1")
        self.assertEqual(switch(fresh).json, changed.json)
        paladin = self.call(self.dm_browser, "GET", f"{self.path}/characters/{paladin_id}").json
        self.assertEqual((paladin["hp"]["current"], paladin["hp"]["maximum"], paladin["hp"]["revision"]), (12, 12, 1))
        self.assertEqual(paladin["play"]["slots"][0]["maximum"], 2)
        bladesinger = next(entry for entry in self.call(self.dm_browser, "GET", self.path).json["characters"]
                           if entry["name"] == "Rowan Kieselgrund")
        sheet = self.call(self.dm_browser, "GET", f"{self.path}/characters/{bladesinger['id']}").json
        self.assertEqual((sheet["className"], sheet["subclass"]["code"]), ("Wizard (Bladesinger)", "bladesinger"))
        self.assertIn("Klingengesang", {feature["name"] for feature in sheet["features"]})
        self.assertEqual(self.action(self.dm_browser, self.dm_csrf, "roll", {"expression": "1d20"}, 1).status_code, 409)
        with self.factory() as db:
            change = db.get(CampaignRulesetChange, (self.campaign.id, 1))
            self.assertEqual((change.previous_code, change.ruleset_code, change.actor_id), ("legacy", "srd-5.2.1", self.dm.id))
            self.assertEqual(activate_import(db, read_snapshot(self.fixture), self.slug)["status"], "already_imported")

    def test_shared_catalog_is_opt_in_and_copies_used_records_once(self):
        sharing = self.path + "/dm/catalog-share"

        def share(enabled, revision):
            return self.call(self.dm_browser, "PUT", sharing, csrf=self.dm_csrf,
                             json={"shared": enabled, "expectedRevision": revision})

        self.assertEqual(share(True, 0).status_code, 403)
        with self.factory.begin() as db:
            db.get(User, self.dm.id).is_admin = True
            other_dm = create_user(db, f"other-dm-{self.tag}", "Weitere Spielleitung", self.password)
            other = Campaign(slug=f"second-{self.tag}", name="Andere Kampagne", ruleset_code="srd-5.2.1")
            db.add(other)
            db.flush()
            db.add(Membership(campaign_id=other.id, user_id=other_dm.id, role=Role.DM))
            hero = Character(campaign_id=other.id, name="Katalogprobe", hp_current=10, hp_max=10)
            db.add(hero)
        dm, dm_csrf = self.login(other_dm.username)
        path, sheet = f"/campaigns/{other.id}", f"/campaigns/{other.id}/characters/{hero.id}"
        invite = self.call(dm, "POST", path + "/invitations", csrf=dm_csrf, json={"role": "PLAYER"})
        player, joined = self.redeem(invite.json["token"])
        self.assertEqual(self.call(dm, "PUT", f"{sheet}/access/{joined.json['user']['id']}", csrf=dm_csrf,
                                   json={"allowed": True}).status_code, 204)

        def action(browser, csrf, command, payload, revision):
            return self.call(browser, "POST", sheet + "/actions", csrf=csrf, json={
                "action": command, "payload": payload, "expectedRevision": revision, "operationId": str(uuid4()),
            })

        player_csrf = joined.json["csrfToken"]
        item = self.call(self.dm_browser, "GET", self.path + "/dm/library/items?q=Wanderstab").json[0]
        spell = self.call(self.dm_browser, "GET", self.path + "/dm/library/spells?q=Funkenspur").json[0]
        request = {"itemId": item["id"], "quantity": 1}
        self.assertEqual(self.call(player, "GET", sheet + "/catalog?q=Wanderstab").json, [])
        self.assertEqual(action(player, player_csrf, "request_item", request, 0).status_code, 404)
        self.assertEqual(share(True, 0).status_code, 200)
        self.assertTrue(self.call(player, "GET", sheet + "/catalog?q=Wanderstab").json[0]["fromSharedCatalog"])
        self.assertEqual(self.call(player, "GET", sheet + "/catalog?kind=spells&q=Funkenspur").json[0]["id"], spell["id"])
        item_path = path + "/dm/library/items/" + item["id"]
        self.assertTrue(self.call(dm, "GET", item_path).json["fromSharedCatalog"])
        self.assertEqual(self.call(dm, "PUT", item_path, csrf=dm_csrf,
                                   json={"name": "Fremde Änderung", "category": "weapon", "expectedRevision": 0}).status_code, 404)
        self.assertEqual(action(player, player_csrf, "assign_spell", {"spellId": spell["id"]}, 0).status_code, 403)

        first = action(player, player_csrf, "request_item", request, 0)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(action(player, player_csrf, "request_item", request, 1).status_code, 200)
        self.assertEqual(action(dm, dm_csrf, "assign_spell", {"spellId": spell["id"]}, 2).status_code, 200)
        self.assertEqual(share(False, 1).status_code, 200)
        self.assertEqual(self.call(dm, "GET", item_path).status_code, 404)
        self.assertEqual(action(player, player_csrf, "request_item", request, 3).status_code, 404)
        approved = self.call(dm, "PUT", sheet + f"/item-requests/{first.json['requestId']}", csrf=dm_csrf, json={"approved": True})
        self.assertEqual(approved.status_code, 204)
        saved = self.call(player, "GET", sheet).json
        self.assertEqual(saved["items"][0]["name"], "Wanderstab")
        self.assertEqual(saved["spells"][0]["name"], "Funkenspur")
        with self.factory() as db:
            for model, source in ((ItemDefinition, item), (SpellDefinition, spell)):
                copies = db.scalars(select(model).where(model.campaign_id == other.id)).all()
                self.assertEqual([copy.catalog_source_id for copy in copies], [UUID(source["id"])])

    def test_short_rest_spends_bladesinger_hit_dice(self):
        with self.factory() as db:
            character_id = db.scalar(select(Character.id).where(
                Character.campaign_id == self.campaign.id, Character.class_name == "Wizard (Bladesinger)",
            ))
        self.sheet = f"{self.path}/characters/{character_id}"
        sheet = self.call(self.dm_browser, "GET", self.sheet).json
        self.assertEqual(sheet["play"]["hitDice"], {"sides": 6, "remaining": 6})
        with patch("vtt.rules.roll_die", return_value=1) as roll:
            result = self.action(self.dm_browser, self.dm_csrf, "short_rest", {"dice": 4}, 0)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json["current"], 9)
            self.assertEqual(roll.call_count, 4)
            roll.assert_called_with(6)
        sheet = self.call(self.dm_browser, "GET", self.sheet).json
        self.assertEqual(sheet["play"]["hitDice"]["remaining"], 2)
        self.assertEqual(self.action(self.dm_browser, self.dm_csrf, "short_rest", {"dice": 4}, 1).status_code, 422)

    def test_dm_legacy_import_keeps_definitions_and_instances_separate(self):
        dm_path = self.path + "/dm"
        result = self.call(self.dm_browser, "GET", dm_path)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(self.import_report["dm"], {
            "monstersAdded": 1, "monstersMissingDexterity": 1, "actionsAdded": 1, "encountersAdded": 1, "participantsAdded": 1,
            "skippedMonsters": 0, "skippedActions": 0, "skippedParticipants": 1,
        })
        encounter = next(item for item in result.json["encounters"] if item["name"] == "Alter Turm")
        view = self.call(self.dm_browser, "GET", self.path + "/encounters/" + encounter["id"]).json
        self.assertEqual(view["status"], "draft")
        self.assertEqual(view["participants"][0]["hpCurrent"], 8)
        self.assertIsNone(view["participants"][0]["bonus"])
        monster = self.call(self.dm_browser, "GET", dm_path + "/library/monsters").json[0]
        definition = self.call(self.dm_browser, "GET", dm_path + "/library/monsters/" + monster["id"]).json
        self.assertEqual(definition["hpMax"], 9)
        self.assertEqual(definition["hpFormula"], "2d6+2")
        self.assertIsNone(definition["dexterity"])
        self.assertEqual(definition["actions"][0]["name"], "Hieb")

    def test_map_realtime_visibility_and_token_ownership(self):
        image = BytesIO()
        Image.new("RGB", (240, 180), "#383f32").save(image, format="PNG")
        image.seek(0)
        map_id = str(uuid4())
        path = self.path + "/maps/" + map_id
        response = self.call(self.dm_browser, "POST", self.path + "/maps", csrf=self.dm_csrf,
                             data={"id": map_id, "name": "Kartenprobe", "image": (image, "test.png")})
        self.assertEqual(response.status_code, 201)
        player, joined = self.redeem(self.invite()["token"])
        self.grant(joined.json["user"]["id"])
        player_csrf = joined.json["csrfToken"]
        self.assertEqual(self.call(player, "GET", path + "/image").status_code, 404)
        self.assertEqual(self.call(player, "GET", self.path + "/maps").json["maps"], [])

        sockets = self.app.extensions["socketio"]
        auth = {"csrf": player_csrf, "campaignId": str(self.campaign.id), "mapId": map_id}
        headers = {"Host": "127.0.0.1:8080", "Origin": ORIGIN}
        rejected = sockets.test_client(self.app, namespace="/maps", flask_test_client=player,
                                       headers=headers, auth=auth)
        self.assertFalse(rejected.is_connected("/maps"))

        def action(browser, csrf, command, payload, revision, request_id=None):
            return self.call(browser, "POST", path + "/commands", csrf=csrf, json={
                "action": command, "payload": payload, "operationId": str(request_id or uuid4()), "expectedRevision": revision,
            })

        added = action(self.dm_browser, self.dm_csrf, "add_token", {"kind": "character", "subjectId": str(self.character.id)}, 0)
        self.assertEqual(added.status_code, 200)
        hero = added.json["tokens"][0]["id"]
        monster = self.call(self.dm_browser, "GET", self.path + "/dm/library/monsters").json[0]
        added = action(self.dm_browser, self.dm_csrf, "add_token", {"kind": "monster", "subjectId": monster["id"]}, 1)
        rival = next(token["id"] for token in added.json["tokens"] if token["kind"] == "monster")
        settings = {"name": "Kartenprobe", "cellWidth": 40, "cellHeight": 40, "originX": 0, "originY": 0,
                    "gridVisible": True, "snap": False, "published": True}
        self.assertEqual(action(self.dm_browser, self.dm_csrf, "settings", settings, 2).status_code, 200)
        self.assertEqual(self.call(player, "GET", path + "/image").content_type, "image/webp")

        wrong_origin = sockets.test_client(self.app, namespace="/maps", flask_test_client=player,
                                           headers={**headers, "Origin": "http://localhost:9000"}, auth=auth)
        self.assertFalse(wrong_origin.is_connected("/maps"))
        observers = [sockets.test_client(self.app, namespace="/maps", flask_test_client=player,
                                         headers=headers, auth=auth) for _ in range(10)]
        try:
            self.assertTrue(all(observer.is_connected("/maps") for observer in observers))
            self.assertEqual(action(player, player_csrf, "move", {"tokenId": rival, "x": 80, "y": 61}, 0).status_code, 403)
            operation = uuid4()
            payload = {"tokenId": hero, "x": 80, "y": 61}
            moved = action(player, player_csrf, "move", payload, 0, operation)
            self.assertEqual(moved.status_code, 200)
            self.assertEqual(moved.json["revision"], 4)
            self.assertEqual(action(player, player_csrf, "move", payload, 0, operation).json, moved.json)
            self.assertEqual(action(player, player_csrf, "move", {**payload, "x": 90}, 0).status_code, 409)
            for observer in observers:
                self.assertEqual([event["name"] for event in observer.get_received("/maps")], ["map_changed"])
            second = action(self.dm_browser, self.dm_csrf, "move", {"tokenId": rival, "x": 160, "y": 120}, 0)
            self.assertEqual(second.status_code, 200)
            self.assertEqual(second.json["revision"], 5)
            latest = self.call(player, "GET", path).json
            token = next(token for token in latest["tokens"] if token["id"] == hero)
            self.assertEqual((token["x"], token["y"]), (80, 61))
            self.assertTrue(token["canMove"])
            self.assertFalse(next(token for token in latest["tokens"] if token["id"] == rival)["canMove"])
            self.assertEqual(action(self.dm_browser, self.dm_csrf, "settings", {**settings, "published": False}, 5).status_code, 200)
            self.assertEqual(self.call(player, "GET", path).status_code, 404)
            self.assertEqual(self.call(player, "GET", path + "/image").status_code, 404)
            for observer in observers:
                self.assertEqual([event["name"] for event in observer.get_received("/maps")], ["map_changed", "map_changed"])
        finally:
            for observer in observers:
                if observer.is_connected("/maps"):
                    observer.disconnect("/maps")

    def test_token_portraits_backfill_replacement_and_map_access(self):
        def image_file(color):
            data = BytesIO()
            Image.new("RGB", (480, 320), color).save(data, format="PNG")
            data.seek(0)
            return data, "test.png"

        def add_map():
            map_id = str(uuid4())
            response = self.call(self.dm_browser, "POST", self.path + "/maps", csrf=self.dm_csrf,
                                 data={"id": map_id, "name": "Porträtprobe", "image": image_file("black")})
            self.assertEqual(response.status_code, 201)
            return self.path + "/maps/" + map_id

        def command(path, action, payload, revision):
            response = self.call(self.dm_browser, "POST", path + "/commands", csrf=self.dm_csrf, json={
                "action": action, "payload": payload, "operationId": str(uuid4()), "expectedRevision": revision,
            })
            self.assertEqual(response.status_code, 200)
            return response.json

        path, other_path = add_map(), add_map()
        hero_subject = {"kind": "character", "subjectId": str(self.character.id)}
        hero = command(path, "add_token", hero_subject, 0)["tokens"][0]
        self.assertIsNone(hero["portraitPath"])
        command(other_path, "add_token", hero_subject, 0)
        monster = self.call(self.dm_browser, "GET", self.path + "/dm/library/monsters").json[0]
        command(path, "add_token", {"kind": "monster", "subjectId": monster["id"]}, 1)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "images").mkdir()
            (root / "enemy").mkdir()
            Image.new("RGBA", (480, 320), (210, 10, 30, 190)).save(root / "images" / "007.png")
            Image.new("RGB", (64, 64), "navy").save(root / "enemy" / "moorlaeufer.jpg")
            runner = self.app.test_cli_runner()
            args = ["vtt", "activate-portraits", "--campaign", self.slug, "--media-root", directory]
            report = runner.invoke(args=args)
            self.assertEqual(report.exit_code, 0, report.output)
            self.assertEqual(json.loads(report.output), {
                "characterPortraitsAdded": 1, "monsterPortraitsAdded": 1, "unavailablePortraits": 1,
            })

            scene = self.call(self.dm_browser, "GET", path).json
            portraits = {token["kind"]: token["portraitPath"] for token in scene["tokens"]}
            avatar = self.call(self.dm_browser, "GET", portraits["character"])
            with Image.open(BytesIO(avatar.data)) as portrait:
                self.assertEqual((portrait.format, portrait.size), ("WEBP", (256, 256)))
                self.assertEqual(portrait.getpixel((128, 128))[3], 190)
            self.assertEqual(self.call(self.dm_browser, "GET", portraits["monster"].replace(path, other_path)).status_code, 404)

            player, joined = self.redeem(self.invite()["token"])
            self.assertEqual(self.call(player, "GET", portraits["character"]).status_code, 404)
            self.assertEqual(self.call(self.app.test_client(), "GET", portraits["monster"]).status_code, 401)
            command(path, "settings", {"name": scene["name"], "cellWidth": 40, "cellHeight": 40, "originX": 0,
                                      "originY": 0, "gridVisible": True, "snap": True, "published": True}, scene["revision"])
            self.assertEqual(self.call(player, "GET", portraits["character"]).content_type, "image/webp")
            self.assertEqual(self.call(player, "GET", portraits["monster"]).content_type, "image/webp")

            upload = f"{path}/tokens/{hero['id']}/portrait"
            self.assertEqual(self.call(player, "PUT", upload, csrf=joined.json["csrfToken"],
                                       data={"image": image_file("lime")}).status_code, 403)
            self.assertEqual(self.call(self.dm_browser, "PUT", upload, csrf=self.dm_csrf,
                                       data={"image": (BytesIO(b"invalid"), "bad.png")}).status_code, 422)
            replaced = self.call(self.dm_browser, "PUT", upload, csrf=self.dm_csrf, data={"image": image_file("lime")})
            self.assertEqual(replaced.status_code, 200, replaced.json)
            newer = next(token["portraitPath"] for token in replaced.json["tokens"] if token["id"] == hero["id"])
            self.assertNotEqual(newer, portraits["character"])
            self.assertEqual(self.call(player, "GET", portraits["character"]).status_code, 404)
            other_scene = self.call(self.dm_browser, "GET", other_path).json
            self.assertEqual(other_scene["tokens"][0]["portraitPath"], newer.replace(path, other_path))
            self.assertEqual(other_scene["revision"], 3)

            report = runner.invoke(args=args)
            self.assertEqual(report.exit_code, 0, report.output)
            self.assertEqual(json.loads(report.output)["characterPortraitsAdded"], 0)
            self.assertEqual(self.call(player, "GET", newer).content_type, "image/webp")

    def test_dm_encounter_revision_and_turn_order(self):
        dm_path = self.path + "/dm"
        player, joined = self.redeem(self.invite()["token"])
        self.assertEqual(self.call(player, "GET", dm_path).status_code, 403)
        self.assertEqual(self.call(player, "POST", "/campaigns", csrf=joined.json["csrfToken"], json={
            "name": "Unzulässige Kampagne", "id": str(uuid4()),
        }).status_code, 403)
        npc = {
            "id": str(uuid4()), "name": "Wachen-NSC", "kind": "npc", "className": "", "species": "",
            "level": 1, "hpMax": 12, "armorClass": 12,
            "abilities": {code: 10 for code in ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")},
        }
        create = self.call(self.dm_browser, "POST", self.path + "/characters", csrf=self.dm_csrf, json=npc)
        self.assertEqual(create.status_code, 201)
        replay = self.call(self.dm_browser, "POST", self.path + "/characters", csrf=self.dm_csrf, json=npc)
        self.assertEqual(replay.json, create.json)
        different = {**npc, "abilities": {**npc["abilities"], "strength": 12}}
        self.assertEqual(self.call(self.dm_browser, "POST", self.path + "/characters", csrf=self.dm_csrf,
                                   json=different).status_code, 409)
        character_id = create.json["id"]
        self.assertEqual(self.call(player, "GET", f"{self.path}/characters/{character_id}").status_code, 404)
        item = self.call(self.dm_browser, "POST", dm_path + "/library/items", csrf=self.dm_csrf, json={
            "id": str(uuid4()), "name": "Wegkreide", "category": "tool",
        })
        self.assertEqual(item.status_code, 201)
        changed = self.call(self.dm_browser, "PUT", dm_path + "/library/items/" + item.json["id"],
                            csrf=self.dm_csrf, json={"name": "Weiße Kreide", "category": "tool", "expectedRevision": 0})
        self.assertEqual(changed.json["revision"], 1)

        monster_data = {"name": "Harmloser Testgeist", "hpMax": 16, "armorClass": 11, "dexterity": 12, "speed": 30,
                        "experience": 25, "notes": "", "actions": [{"name": "Windstoß", "description": "Testaktion"}]}
        monster = self.call(self.dm_browser, "POST", dm_path + "/library/monsters", csrf=self.dm_csrf,
                            json={**monster_data, "id": str(uuid4())})
        self.assertEqual(monster.status_code, 201)
        monster_id = monster.json["id"]
        encounter_id = str(uuid4())
        path = self.path + "/encounters/" + encounter_id
        created = self.call(self.dm_browser, "POST", self.path + "/encounters", csrf=self.dm_csrf,
                            json={"id": encounter_id, "name": "Turmprobe"})
        self.assertEqual(created.status_code, 201)
        self.assertEqual(self.call(player, "GET", path).status_code, 403)

        def action(action_name, payload, expected, operation=None):
            return self.call(self.dm_browser, "POST", path + "/commands", csrf=self.dm_csrf, json={
                "action": action_name, "payload": payload, "expectedRevision": expected,
                "operationId": str(operation or uuid4()),
            })

        self.assertEqual(action("start", {}, 0).status_code, 422)
        self.assertEqual(action("add", {"kind": "character", "subjectId": character_id, "quantity": 1}, 0).status_code, 200)
        operation = uuid4()
        payload = {"kind": "monster", "subjectId": monster_id, "quantity": 2}
        added = action("add", payload, 1, operation)
        self.assertEqual(added.status_code, 200)
        self.assertEqual(action("add", payload, 1, operation).json, added.json)
        self.assertEqual(action("roll_missing", {}, 1).status_code, 409)
        updated = self.call(self.dm_browser, "PUT", dm_path + "/library/monsters/" + monster_id, csrf=self.dm_csrf,
                            json={**monster_data, "hpMax": 25, "expectedRevision": 0})
        self.assertEqual(updated.json["hpMax"], 25)
        self.assertEqual(self.call(self.dm_browser, "PUT", dm_path + "/library/monsters/" + monster_id,
                                   csrf=self.dm_csrf, json={**monster_data, "expectedRevision": 0}).status_code, 409)
        participants = added.json["participants"]
        self.assertEqual([entry["hpMax"] for entry in participants], [12, 16, 16])
        for revision, participant in enumerate(participants, 2):
            self.assertEqual(action("initiative", {"participantId": participant["id"], "value": 12}, revision).status_code, 200)
        started = action("start", {}, 5).json
        ids = [row["id"] for row in participants]
        self.assertEqual(started["currentTurn"], ids[0])
        self.assertEqual(action("monster_hp", {"participantId": ids[1], "current": 3}, 6).json["participants"][1]["hpCurrent"], 3)
        self.assertEqual(action("advance", {}, 7).json["currentTurn"], ids[1])
        self.assertEqual(action("advance", {}, 8).json["currentTurn"], ids[2])
        view = action("advance", {}, 9).json
        self.assertEqual((view["round"], view["currentTurn"]), (2, ids[0]))
        self.assertEqual([entry["hpCurrent"] for entry in view["participants"]], [12, 3, 16])
        archived = self.call(self.dm_browser, "POST", f"{self.path}/characters/{character_id}/actions", csrf=self.dm_csrf, json={
            "action": "set_active", "payload": {"active": False}, "expectedRevision": 0, "operationId": str(uuid4()),
        })
        self.assertEqual(archived.status_code, 200)
        self.assertEqual(action("advance", {}, 10).json["currentTurn"], ids[1])
        self.assertEqual(action("advance", {}, 11).json["currentTurn"], ids[2])
        view = action("advance", {}, 12).json
        self.assertEqual((view["round"], view["currentTurn"]), (3, ids[1]))
        self.assertFalse(view["participants"][0]["active"])
        self.assertEqual(action("finish", {}, 13).json["status"], "finished")

    def test_item_request_approval_and_equipment_are_atomic(self):
        player, joined = self.redeem(self.invite()["token"])
        self.grant(joined.json["user"]["id"])
        csrf = joined.json["csrfToken"]
        request_item = self.call(player, "GET", self.sheet + "/catalog?q=Wander").json[0]
        requested = self.action(player, csrf, "request_item", {"itemId": request_item["id"], "quantity": 2}, 0)
        self.assertEqual(requested.status_code, 200)
        path = self.sheet + "/item-requests/" + requested.json["requestId"]
        self.assertEqual(self.call(player, "PUT", path, csrf=csrf, json={"approved": True}).status_code, 403)
        for _ in range(2):
            self.assertEqual(self.call(self.dm_browser, "PUT", path, csrf=self.dm_csrf,
                                       json={"approved": True}).status_code, 204)
        sheet = self.call(player, "GET", self.sheet).json
        self.assertEqual(sheet["hp"]["revision"], 2)
        stack = next(item for item in sheet["items"] if not item["equipped"] and item["name"] == "Wanderstab")
        self.assertEqual(stack["quantity"], 2)
        self.assertEqual(self.action(player, csrf, "equip", {"stackId": stack["id"], "quantity": 3}, 2).status_code, 422)
        self.assertEqual(self.action(player, csrf, "equip", {"stackId": stack["id"], "quantity": 2}, 2).status_code, 200)
        stacks = [item for item in self.call(player, "GET", self.sheet).json["items"] if item["name"] == "Wanderstab"]
        self.assertEqual([(stack["quantity"], stack["equipped"]) for stack in stacks], [(3, True)])

    def test_journal_visibility_permissions_and_retries(self):
        player, joined = self.redeem(self.invite()["token"])
        guest, guest_joined = self.redeem(self.invite("SPECTATOR")["token"], "guest")
        path = self.path + "/journal"
        topics = self.call(self.dm_browser, "GET", path).json["topics"]
        self.assertEqual(len(topics), 1)
        imported = f"{path}/{topics[0]['id']}"
        self.assertEqual(self.call(player, "GET", path).json["topics"], [])
        self.assertEqual(self.call(player, "GET", imported).status_code, 404)
        self.assertEqual(self.call(self.dm_browser, "GET", imported).json["entries"][0]["author"], "Ilyra Mooswacht")
        self.assertEqual(self.call(self.dm_browser, "PUT", imported + "/visibility", csrf=self.dm_csrf,
                                   json={"visibility": "shared", "expectedRevision": 0}).status_code, 200)
        self.assertEqual(self.call(guest, "GET", imported).status_code, 200)
        body = {"id": str(uuid4()), "body": "Öffentlicher Testeintrag"}
        self.assertEqual(self.call(guest, "POST", imported + "/entries", csrf=guest_joined.json["csrfToken"],
                                   json=body).status_code, 403)
        for _ in range(2):
            self.assertEqual(self.call(player, "POST", imported + "/entries", csrf=joined.json["csrfToken"],
                                       json=body).status_code, 204)
        self.assertEqual(len(self.call(player, "GET", imported).json["entries"]), 2)
        self.assertEqual(self.call(self.dm_browser, "PUT", imported + "/visibility", csrf=self.dm_csrf,
                                   json={"visibility": "dm", "expectedRevision": 0}).status_code, 409)
        note = {"id": str(uuid4()), "title": "Sitzung", "kind": "session", "visibility": "shared"}
        self.assertEqual(self.call(self.dm_browser, "POST", path, csrf=self.dm_csrf, json=note).status_code, 201)
        self.assertEqual(self.call(player, "POST", f"{path}/{note['id']}/entries", csrf=joined.json["csrfToken"],
                                   json={"id": str(uuid4()), "body": "Nicht erlaubt"}).status_code, 403)

    def test_import_is_lossless_idempotent_and_uses_named_columns(self):
        original = fingerprint(self.fixture)
        self.assertEqual(self.import_report["tables"]["inventory"], {"active": 1, "exception": 1})
        self.assertEqual(self.import_report["issues"]["error:missing_encounter_enemy"], 1)
        self.assertEqual(self.import_report["issues"]["error:missing_encounter_map"], 1)
        runner = self.app.test_cli_runner()
        dry_run = runner.invoke(args=["vtt", "import-legacy", str(self.fixture), "--campaign", self.slug, "--dry-run"])
        self.assertEqual(dry_run.exit_code, 0)
        self.assertIn('"status": "dry_run"', dry_run.output)
        with self.factory.begin() as db:
            run = db.scalar(select(ImportRun).where(ImportRun.campaign_id == self.campaign.id))
            report = activate_import(db, read_snapshot(self.fixture), self.slug)
            payloads = db.scalars(
                select(LegacyRow.payload).where(LegacyRow.run_id == run.id, LegacyRow.source_table == "retained_values")
                .order_by(LegacyRow.ordinal),
            ).all()
            self.assertEqual([payload["value"] for payload in payloads], [
                None, {"encoding": "base64-blob", "value": "AP8="},
                {"encoding": "real-hex", "value": "0x1.0000000000000p-1"},
                {"encoding": "base64-text", "value": "AA=="}, "",
            ])
            self.assertEqual(db.scalar(select(func.count()).select_from(LegacyRow).where(LegacyRow.run_id == run.id)),
                             report["rows"])
            self.assertGreater(db.scalar(select(func.count()).select_from(ImportIssue).where(ImportIssue.run_id == run.id)), 0)
            self.assertEqual(report["status"], "already_imported")
            self.assertEqual(report["runId"], self.import_report["runId"])
        with tempfile.TemporaryDirectory() as directory:
            changed = Path(directory) / "changed.sqlite"
            changed.write_bytes(self.fixture.read_bytes())
            with closing(sqlite3.connect(changed)) as sqlite, sqlite:
                sqlite.execute("UPDATE character SET hp_current = 5 WHERE id = 1")
            with self.factory.begin() as db, self.assertRaises(ImportFailure):
                activate_import(db, read_snapshot(changed), self.slug)
        self.assertEqual(fingerprint(self.fixture), original)
        sheet = self.call(self.dm_browser, "GET", self.sheet).json
        self.assertEqual(sheet["hp"], {"current": 12, "maximum": 20, "revision": 0})
        self.assertEqual(sheet["savingThrows"]["strength"], 2)
        self.assertEqual(sheet["abilities"]["strength"]["modifier"], -1)
        self.assertNotIn("Private fixture notes", str(sheet))
        self.assertEqual(sum(item["quantity"] for item in sheet["items"]), 4)
        self.assertEqual(sheet["spells"][0]["level"], 1)
        self.assertEqual(sheet["slotOverride"][:2], [3, 1])

    def test_roles_and_character_revocation(self):
        player, joined = self.redeem(self.invite()["token"])
        self.assertEqual(joined.status_code, 200)
        player_id = joined.json["user"]["id"]
        player_csrf = joined.json["csrfToken"]
        self.assertEqual(self.call(player, "GET", self.path).json["characters"], [])
        self.assertEqual(self.call(player, "GET", self.sheet).status_code, 404)
        self.assertEqual(self.call(player, "GET", self.path + "/management").status_code, 403)
        self.grant(player_id)
        self.assertTrue(self.call(player, "GET", self.sheet).json["canEditHp"])
        self.grant(player_id, False)
        self.assertEqual(self.call(player, "GET", self.sheet).status_code, 404)
        self.assertEqual(self.call(player, "POST", self.path + "/invitations",
                                   csrf=player_csrf, json={"role": "PLAYER"}).status_code, 403)

        guest, joined = self.redeem(self.invite("SPECTATOR")["token"], "guest")
        self.assertEqual(joined.status_code, 200)
        self.grant(joined.json["user"]["id"])
        self.assertFalse(self.call(guest, "GET", self.sheet).json["canEditHp"])
        self.assertEqual(self.call(guest, "PATCH", self.sheet + "/hp", csrf=joined.json["csrfToken"], json={
            "current": 9, "expectedRevision": 0, "operationId": str(uuid4()),
        }).status_code, 403)

    def test_admin_without_membership_and_other_campaign_are_isolated(self):
        username = f"admin-{self.tag}"
        command_args = ["vtt", "bootstrap-admin", username, "--display-name", "Operations"]
        runner = self.app.test_cli_runner()
        created = runner.invoke(args=command_args, input=f"{self.password}\n{self.password}\n")
        self.assertEqual(created.exit_code, 0)
        self.assertEqual(runner.invoke(args=command_args).exit_code, 1)
        with self.factory.begin() as db:
            other = Campaign(slug=f"other-{self.tag}", name="Andere Kampagne", ruleset_code="legacy")
            db.add(other)
            db.flush()
            activate_import(db, read_snapshot(self.fixture), other.slug)
            foreign = db.scalar(select(Character).where(Character.campaign_id == other.id).limit(1))
        outsider, _ = self.login(username)
        self.assertEqual(self.call(outsider, "GET", "/campaigns").json, [])
        self.assertEqual(self.call(outsider, "GET", self.sheet).status_code, 404)
        self.assertEqual(self.call(self.dm_browser, "GET", f"/campaigns/{other.id}").status_code, 404)
        self.assertEqual(self.call(self.dm_browser, "GET", f"{self.path}/characters/{foreign.id}").status_code, 404)

    def test_origin_csrf_and_session_revocation(self):
        anonymous = self.app.test_client()
        self.assertEqual(self.call(anonymous, "GET", self.sheet).status_code, 401)
        self.assertEqual(self.call(anonymous, "POST", "/session", origin="http://localhost:9000", json={
            "username": self.dm.username, "password": self.password,
        }).status_code, 403)
        self.assertEqual(self.call(self.dm_browser, "POST", self.path + "/invitations",
                                   json={"role": "PLAYER"}).status_code, 403)
        self.assertEqual(self.call(self.dm_browser, "POST", "/session/logout", origin=None,
                                   csrf=self.dm_csrf).status_code, 403)
        session_cookie = self.dm_browser.get_cookie("vtt_session", domain="127.0.0.1")
        self.assertTrue(session_cookie.http_only)
        self.assertEqual(session_cookie.same_site, "Lax")
        self.assertEqual(self.call(self.dm_browser, "POST", "/session/logout", csrf=self.dm_csrf).status_code, 204)
        another = self.app.test_client()
        another.set_cookie("vtt_session", session_cookie.value, domain="127.0.0.1")
        self.assertEqual(self.call(another, "GET", self.sheet).status_code, 401)

    def test_invitation_expiry_revocation_and_atomic_redemption(self):
        revoked = self.invite()
        response = self.call(self.dm_browser, "DELETE", self.path + "/invitations/" + revoked["id"], csrf=self.dm_csrf)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.redeem(revoked["token"])[1].status_code, 404)
        expired = self.invite()
        with self.factory.begin() as db:
            invite = db.get(Invitation, UUID(expired["id"]))
            invite.expires_at = now() - timedelta(minutes=1)
        self.assertEqual(self.redeem(expired["token"])[1].status_code, 404)

        active = self.invite()
        with self.factory() as db:
            invite = db.get(Invitation, UUID(active["id"]))
            self.assertEqual(invite.token_digest, digest(active["token"]))
        barrier = Barrier(2)

        def redeem_together(prefix):
            barrier.wait(timeout=5)
            return self.redeem(active["token"], prefix)[1].status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = sorted(pool.map(redeem_together, ("alpha", "beta")))
        self.assertEqual(responses, [200, 404])
        with self.factory() as db:
            count = db.scalar(select(func.count()).select_from(User).where(
                User.username.in_([f"alpha-{self.tag}", f"beta-{self.tag}"]),
            ))
        self.assertEqual(count, 1)

    def test_hp_revision_conflict_idempotency_and_persistence(self):
        path = self.sheet + "/hp"
        barrier = Barrier(2)

        def update(number):
            # Separate browser tabs share a session but submit independent operation IDs.
            tab = self.app.test_client()
            session_cookie = self.dm_browser.get_cookie("vtt_session", domain="127.0.0.1")
            tab.set_cookie("vtt_session", session_cookie.value, domain="127.0.0.1")
            body = {"current": number, "expectedRevision": 0, "operationId": str(uuid4())}
            barrier.wait(timeout=5)
            return self.call(tab, "PATCH", path, csrf=self.dm_csrf, json=body), body

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = sorted(pool.map(update, (8, 9)), key=lambda entry: entry[0].status_code)
        accepted, failed = results
        self.assertEqual([accepted[0].status_code, failed[0].status_code], [200, 409])
        self.assertEqual(failed[0].json["error"]["details"]["hp"], accepted[0].json)
        repeat = self.call(self.dm_browser, "PATCH", path, csrf=self.dm_csrf, json=accepted[1])
        self.assertEqual(repeat.json, accepted[0].json)
        self.assertEqual(self.call(self.dm_browser, "PATCH", path, csrf=self.dm_csrf, json={
            **accepted[1], "current": 10,
        }).status_code, 409)
        self.assertEqual(self.call(self.dm_browser, "PATCH", path, csrf=self.dm_csrf, json={
            "current": 21, "expectedRevision": 1, "operationId": str(uuid4()),
        }).status_code, 422)
        with self.factory() as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(HpChange).where(
                HpChange.character_id == self.character.id,
            )), 1)
        restarted = create_app({"VTT_DATABASE_URL": self.database_url, "VTT_ORIGIN": ORIGIN})
        try:
            tab = restarted.test_client()
            session_cookie = self.dm_browser.get_cookie("vtt_session", domain="127.0.0.1")
            tab.set_cookie("vtt_session", session_cookie.value, domain="127.0.0.1")
            sheet = self.call(tab, "GET", self.sheet).json
            self.assertEqual(sheet["hp"], accepted[0].json)
            self.assertEqual(sheet["hpHistory"][0]["current"], accepted[1]["current"])
            self.assertEqual(sheet["hpHistory"][0]["previous"], 12)
        finally:
            restarted.extensions["vtt_sessions"].kw["bind"].dispose()

    def test_ten_sessions_read_the_campaign_concurrently(self):
        barrier = Barrier(10)

        def verify_session(_):
            barrier.wait(timeout=10)
            client, _csrf = self.login(self.dm.username)
            session_cookie = client.get_cookie("vtt_session", domain="127.0.0.1")
            response = self.call(client, "GET", self.sheet)
            return digest(session_cookie.value), response.status_code

        # setUp already logged in once for this test. Use a fresh second account to exercise the exact window size.
        with self.factory.begin() as db:
            user = create_user(db, f"load-{self.tag}", "Load test", self.password)
            db.add(Membership(campaign_id=self.campaign.id, user_id=user.id, role=Role.DM))
        self.dm = user
        with ThreadPoolExecutor(max_workers=10) as pool:
            results = list(pool.map(verify_session, range(10)))
        self.assertEqual(len({token for token, _status in results}), 10)
        self.assertTrue(all(status == 200 for _token, status in results))
        blocked = self.call(self.app.test_client(), "POST", "/session", json={
            "username": user.username, "password": self.password,
        })
        self.assertEqual(blocked.status_code, 429)
        self.assertGreater(int(blocked.headers["Retry-After"]), 0)


if __name__ == "__main__":
    unittest.main()
