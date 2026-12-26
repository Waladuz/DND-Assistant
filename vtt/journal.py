from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .campaigns import campaign_view, require_membership
from .errors import VttError, invalid, not_found
from .identity import now, validated_label
from .legacy_snapshot import pg_text
from .models import Campaign, Character, ImportRun, JournalEntry, JournalTopic, LegacyRow, Role, User


def topic_view(topic: JournalTopic) -> dict:
    return {"id": str(topic.id), "title": topic.title, "visibility": topic.visibility, "kind": topic.kind,
            "revision": topic.revision, "updatedAt": topic.updated_at.isoformat()}


def journal_view(db: Session, campaign_id: UUID, actor: User) -> dict:
    membership = require_membership(db, campaign_id, actor.id)
    statement = select(JournalTopic).where(JournalTopic.campaign_id == campaign_id)
    if membership.role != Role.DM:
        statement = statement.where(JournalTopic.visibility == "shared")
    return {
        "campaign": campaign_view(db.get(Campaign, campaign_id), membership.role),
        "topics": [topic_view(topic) for topic in db.scalars(statement.order_by(
            JournalTopic.updated_at.desc(), JournalTopic.id,
        ))],
    }


def get_topic(db: Session, campaign_id: UUID, topic_id: UUID, role: str, *, write: bool = False) -> JournalTopic:
    statement = select(JournalTopic).where(JournalTopic.campaign_id == campaign_id, JournalTopic.id == topic_id)
    if role != Role.DM:
        statement = statement.where(JournalTopic.visibility == "shared")
    topic = db.scalar(statement.with_for_update(read=not write))
    if topic is None:
        raise not_found()
    return topic


def topic_details(db: Session, campaign_id: UUID, topic_id: UUID, actor: User) -> dict:
    membership = require_membership(db, campaign_id, actor.id)
    topic = get_topic(db, campaign_id, topic_id, membership.role)
    entries = db.execute(select(JournalEntry, User.display_name, Character.name)
                         .outerjoin(User, User.id == JournalEntry.author_id)
                         .outerjoin(Character, Character.id == JournalEntry.author_character_id)
                         .where(JournalEntry.topic_id == topic.id).order_by(JournalEntry.created_at, JournalEntry.id))
    return {
        "topic": topic_view(topic),
        "entries": [
            {"id": str(entry.id), "body": entry.body, "author": character_name or username,
             "createdAt": entry.created_at.isoformat()} for entry, username, character_name in entries
        ],
    }


def entry_text(value) -> str:
    if isinstance(value, str) and 1 <= len(value.strip()) <= 20000 and pg_text(value):
        return value.strip()
    raise invalid("Der Eintrag braucht 1 bis 20.000 Zeichen.")


def validate_visibility(value):
    if value not in ("dm", "shared"):
        raise invalid("Die Sichtbarkeit muss Spielleitung oder Kampagne sein.")
    return value


def create_topic(db: Session, campaign_id: UUID, actor: User, topic_id: UUID, title, kind, visibility) -> dict:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    title = validated_label(title, "Der Titel", 200)
    visibility = validate_visibility(visibility)
    if kind not in ("journal", "session"):
        raise invalid("Wähle Journal oder Sitzungsnotizen.")
    topic = db.scalar(insert(JournalTopic).values(
        id=topic_id, campaign_id=campaign_id, title=title, kind=kind, visibility=visibility, created_by=actor.id,
    ).on_conflict_do_nothing(index_elements=[JournalTopic.id]).returning(JournalTopic))
    if topic is None:
        topic = get_topic(db, campaign_id, topic_id, Role.DM)
        if (topic.created_by, topic.title, topic.kind) != (actor.id, title, kind):
            raise VttError(409, "operation_conflict", "Diese Anfrage wurde bereits verarbeitet.")
    return topic_view(topic)


def add_entry(db: Session, campaign_id: UUID, topic_id: UUID, actor: User, entry_id: UUID, body) -> None:
    membership = require_membership(db, campaign_id, actor.id, lock=True)
    topic = get_topic(db, campaign_id, topic_id, membership.role, write=True)
    if membership.role != Role.DM and (membership.role != Role.PLAYER or topic.kind != "journal"):
        raise VttError(403, "forbidden", "Du kannst in diesem Bereich nur lesen.")
    body = entry_text(body)
    inserted = db.scalar(insert(JournalEntry).values(
        id=entry_id, campaign_id=campaign_id, topic_id=topic_id, author_id=actor.id, body=body,
    ).on_conflict_do_nothing(index_elements=[JournalEntry.id]).returning(JournalEntry.id))
    if inserted is None:
        previous = db.get(JournalEntry, entry_id)
        if (previous.topic_id, previous.author_id, previous.body) != (topic_id, actor.id, body):
            raise VttError(409, "operation_conflict", "Diese Anfrage wurde bereits verarbeitet.")
    else:
        topic.updated_at = now()


def set_visibility(db: Session, campaign_id: UUID, topic_id: UUID, actor: User, visibility, revision: int) -> dict:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    topic = get_topic(db, campaign_id, topic_id, Role.DM, write=True)
    visibility = validate_visibility(visibility)
    if topic.visibility != visibility:
        if topic.revision != revision:
            raise VttError(409, "revision_conflict", "Die Sichtbarkeit wurde inzwischen geändert.")
        topic.visibility = visibility
        topic.revision += 1
        topic.updated_at = now()
    return topic_view(topic)


def legacy_time(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        time = datetime.fromisoformat(value)
    except ValueError:
        return None
    return time.replace(tzinfo=UTC) if time.tzinfo is None else time


def backfill_journal(db: Session, campaign_id: UUID, run_id: UUID) -> dict:
    if db.scalar(select(ImportRun.id).where(ImportRun.id == run_id, ImportRun.campaign_id == campaign_id)) is None:
        raise not_found()
    rows = db.scalars(select(LegacyRow).where(LegacyRow.run_id == run_id, LegacyRow.source_table.in_(
        ("journalTopics", "journalItems", "character"),
    )).order_by(LegacyRow.ordinal)).all()
    authors = {r.payload["id"]: r.target_id for r in rows if r.source_table == "character" and r.target_id}
    existing = {topic.legacy_ordinal: topic.id for topic in db.scalars(select(JournalTopic).where(
        JournalTopic.campaign_id == campaign_id, JournalTopic.legacy_ordinal.is_not(None),
    ))}
    topics = {}
    created_topics = created_entries = skipped = 0
    for row in (r for r in rows if r.source_table == "journalTopics"):
        data = row.payload
        key = data.get("ID")
        if type(key) is not int:
            skipped += 1
            continue
        if row.ordinal in existing:
            topics[key] = existing[row.ordinal]
            continue
        title, created, updated = data.get("Name"), legacy_time(data.get("CreationDate")), legacy_time(data.get("ChangeDate"))
        if not isinstance(title, str) or not pg_text(title) or not 1 <= len(title.strip()) <= 200 or not created:
            skipped += 1
            continue
        topic_id = uuid4()
        db.execute(insert(JournalTopic).values(
            id=topic_id, campaign_id=campaign_id, title=title.strip(), kind="journal", visibility="dm",
            legacy_ordinal=row.ordinal, created_at=created, updated_at=updated or created,
        ))
        topics[key] = topic_id
        created_topics += 1
    for row in (r for r in rows if r.source_table == "journalItems"):
        data = row.payload
        body, created = data.get("Text"), legacy_time(data.get("CreationDate"))
        topic_key, author_key = data.get("journalTopicID"), data.get("CharaID")
        topic_id = topics.get(topic_key) if type(topic_key) is int else None
        if not isinstance(body, str) or not pg_text(body) or not 1 <= len(body.strip()) <= 20000 or not created or not topic_id:
            skipped += 1
            continue
        added = db.scalar(insert(JournalEntry).values(
            campaign_id=campaign_id, topic_id=topic_id, body=body,
            author_character_id=authors.get(author_key) if type(author_key) is int else None,
            legacy_ordinal=row.ordinal, created_at=created,
        ).on_conflict_do_nothing(index_elements=[JournalEntry.campaign_id, JournalEntry.legacy_ordinal])
            .returning(JournalEntry.id))
        created_entries += int(added is not None)
    return {"topicsAdded": created_topics, "entriesAdded": created_entries, "skipped": skipped}
