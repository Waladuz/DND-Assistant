import json
import re
import sqlite3
from pathlib import Path
from uuid import uuid4

import click
from flask import current_app
from flask.cli import AppGroup
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError

from .errors import VttError
from .identity import create_user, prune_auth, validated_label, validated_username
from .journal import backfill_journal
from .legacy_encounters import backfill_dm
from .legacy_maps import activate_staged_maps
from .legacy_import import activate_import, plan_import
from .legacy_portraits import activate_staged_portraits
from .legacy_snapshot import ImportFailure, read_snapshot
from .models import Campaign, ImportRun, Membership, Role, User

commands = AppGroup("vtt")
SLUG_PATTERN = re.compile(r"[a-z0-9][a-z0-9-]{1,39}")
BOOTSTRAP_LOCK = 406_372_594


def factory():
    return current_app.extensions["vtt_sessions"]


@commands.command("bootstrap-admin")
@click.argument("username")
@click.option("--display-name", prompt="Anzeigename")
@click.option("--campaign", help="Slug der Kampagne, die dieser Admin als DM leitet.")
def bootstrap_admin(username: str, display_name: str, campaign: str | None):
    """Erstes Betriebskonto lokal anlegen."""
    try:
        with factory().begin() as db:
            db.execute(select(func.pg_advisory_xact_lock(BOOTSTRAP_LOCK)))
            if db.scalar(select(User.id).where(User.is_admin).limit(1)) is not None:
                raise click.ClickException("Es gibt bereits ein Betriebskonto.")
            target = db.scalar(select(Campaign).where(Campaign.slug == campaign)) if campaign else None
            if campaign and target is None:
                raise click.ClickException("Die angegebene Kampagne existiert nicht.")
            password = click.prompt("Passwort", hide_input=True, confirmation_prompt=True)
            admin = create_user(db, username, display_name, password, is_admin=True)
            if target:
                db.add(Membership(campaign_id=target.id, user_id=admin.id, role=Role.DM))
    except VttError as error:
        raise click.ClickException(error.message) from None
    except SQLAlchemyError:
        raise click.ClickException("Das Betriebskonto konnte nicht gespeichert werden.") from None
    click.echo("Betriebskonto angelegt.")


@commands.command("create-campaign")
@click.argument("slug")
@click.argument("name")
@click.option("--dm", help="Benutzername eines bestehenden Kontos für die Spielleitung.")
def create_campaign(slug: str, name: str, dm: str | None):
    """Eine lokale Legacy-Zielkampagne anlegen."""
    if not SLUG_PATTERN.fullmatch(slug):
        raise click.ClickException("Der Slug braucht 2 bis 40 Kleinbuchstaben, Zahlen oder Bindestriche.")
    try:
        with factory().begin() as db:
            name = validated_label(name, "Der Kampagnenname", 100)
            dm_id = None
            if dm is not None:
                dm_id = db.scalar(select(User.id).where(User.username == validated_username(dm)))
                if dm_id is None:
                    raise click.ClickException("Das Konto für die Spielleitung existiert nicht.")
            campaign_id = db.scalar(
                insert(Campaign).values(slug=slug, name=name, ruleset_code="legacy")
                .on_conflict_do_nothing(index_elements=[Campaign.slug]).returning(Campaign.id),
            )
            if campaign_id is None:
                raise click.ClickException("Eine Kampagne mit diesem Slug existiert bereits.")
            if dm_id is not None:
                db.add(Membership(campaign_id=campaign_id, user_id=dm_id, role=Role.DM))
    except VttError as error:
        raise click.ClickException(error.message) from None
    except SQLAlchemyError:
        raise click.ClickException("Die Kampagne konnte nicht gespeichert werden.") from None
    click.echo("Kampagne angelegt.")


@commands.command("import-legacy")
@click.argument("snapshot_path", type=click.Path(path_type=Path, exists=True, dir_okay=False, readable=True))
@click.option("--campaign", required=True, help="Slug der Zielkampagne.")
@click.option("--dry-run", is_flag=True, help="Importbericht berechnen, ohne PostgreSQL zu beschreiben.")
@click.option("--media-root", type=click.Path(path_type=Path, exists=True, file_okay=False))
def import_legacy(snapshot_path: Path, campaign: str, dry_run: bool, media_root: Path | None):
    """Einen abgeschlossenen SQLite-Snapshot lesend übernehmen."""
    try:
        snapshot = read_snapshot(snapshot_path)
        if dry_run:
            result = {**plan_import(snapshot, uuid4(), media_root).report(), "status": "dry_run"}
        else:
            with factory().begin() as db:
                result = activate_import(db, snapshot, campaign, media_root)
    except ImportFailure as error:
        raise click.ClickException(str(error)) from None
    except (OSError, sqlite3.Error):
        raise click.ClickException("Der SQLite-Snapshot konnte nicht vollständig gelesen werden.") from None
    except SQLAlchemyError:
        raise click.ClickException("Der PostgreSQL-Import ist fehlgeschlagen und wurde zurückgerollt.") from None
    click.echo(json.dumps(result, indent=2, sort_keys=True))


@commands.command("prune-auth")
def prune_auth_command():
    """Abgelaufene Sitzungen und Rate-Limit-Einträge aus der lokalen Datenbank entfernen."""
    with factory().begin() as db:
        prune_auth(db)
    click.echo("Abgelaufene Authentifizierungseinträge entfernt.")


@commands.command("activate-journal")
@click.option("--campaign", required=True, help="Slug der importierten Zielkampagne.")
def activate_journal(campaign: str):
    """Journal aus dem bestehenden Import für die Spielleitung übernehmen."""
    try:
        with factory().begin() as db:
            target = db.scalar(select(Campaign).where(Campaign.slug == campaign).with_for_update())
            if target is None:
                raise click.ClickException("Die Zielkampagne existiert nicht.")
            run = db.scalar(select(ImportRun.id).where(ImportRun.campaign_id == target.id))
            if run is None:
                raise click.ClickException("Für die Kampagne liegt kein Legacy-Import vor.")
            result = backfill_journal(db, target.id, run)
    except SQLAlchemyError:
        raise click.ClickException("Die Journalübernahme wurde zurückgerollt.") from None
    click.echo(json.dumps(result, indent=2))


@commands.command("activate-dm")
@click.option("--campaign", required=True, help="Slug der importierten Zielkampagne.")
def activate_dm(campaign: str):
    """Monster und Begegnungsentwürfe aus dem bestehenden Import übernehmen."""
    try:
        with factory().begin() as db:
            target = db.scalar(select(Campaign).where(Campaign.slug == campaign).with_for_update())
            if target is None:
                raise click.ClickException("Die Zielkampagne existiert nicht.")
            run = db.scalar(select(ImportRun.id).where(ImportRun.campaign_id == target.id))
            if run is None:
                raise click.ClickException("Für die Kampagne liegt kein Legacy-Import vor.")
            result = backfill_dm(db, target.id, run)
    except SQLAlchemyError:
        raise click.ClickException("Die Übernahme wurde zurückgerollt.") from None
    click.echo(json.dumps(result, indent=2))


@commands.command("activate-maps")
@click.option("--campaign", required=True, help="Slug der importierten Zielkampagne.")
@click.option("--media-root", required=True, type=click.Path(path_type=Path, exists=True, file_okay=False))
def activate_maps(campaign: str, media_root: Path):
    """Lokale Legacy-Kartenbilder als private Battle Maps übernehmen."""
    try:
        with factory().begin() as db:
            target = db.scalar(select(Campaign).where(Campaign.slug == campaign).with_for_update())
            if target is None:
                raise click.ClickException("Die Zielkampagne existiert nicht.")
            run = db.scalar(select(ImportRun.id).where(ImportRun.campaign_id == target.id))
            if run is None:
                raise click.ClickException("Für die Kampagne liegt kein Legacy-Import vor.")
            result = activate_staged_maps(db, target.id, run, media_root)
    except SQLAlchemyError:
        raise click.ClickException("Die Kartenübernahme wurde zurückgerollt.") from None
    click.echo(json.dumps(result, indent=2))


@commands.command("activate-portraits")
@click.option("--campaign", required=True, help="Slug der importierten Zielkampagne.")
@click.option("--media-root", required=True, type=click.Path(path_type=Path, exists=True, file_okay=False))
def activate_portraits(campaign: str, media_root: Path):
    """Fehlende Tokenbilder aus den lokalen Legacy-Medien ergänzen."""
    try:
        with factory().begin() as db:
            target = db.scalar(select(Campaign).where(Campaign.slug == campaign).with_for_update())
            if target is None:
                raise click.ClickException("Die Zielkampagne existiert nicht.")
            run = db.scalar(select(ImportRun.id).where(ImportRun.campaign_id == target.id))
            if run is None:
                raise click.ClickException("Für die Kampagne liegt kein Legacy-Import vor.")
            result = activate_staged_portraits(db, target.id, run, media_root)
    except SQLAlchemyError:
        raise click.ClickException("Die Porträtübernahme wurde zurückgerollt.") from None
    click.echo(json.dumps(result, indent=2))
