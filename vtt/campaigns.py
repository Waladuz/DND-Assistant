from datetime import timedelta
from secrets import token_urlsafe
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .errors import VttError, invalid, not_found
from .identity import create_user, digest, now, valid_token
from .inventory import requests_view
from .models import Campaign, Character, CharacterAccess, Invitation, Membership, Role, RulesetVersion, User
from .rulebooks import RULEBOOKS, Rulebook

INVITATION_LIFETIME = timedelta(hours=48)


def require_membership(
    db: Session, campaign_id: UUID, user_id: UUID, *, dm: bool = False, lock: bool = False,
) -> Membership:
    membership = db.get(
        Membership, (campaign_id, user_id), with_for_update={"read": True} if lock else None,
    )
    if membership is None:
        raise not_found()
    if dm and membership.role != Role.DM:
        raise VttError(403, "forbidden", "Diese Aktion ist der Spielleitung vorbehalten.")
    return membership


def campaign_view(campaign: Campaign, role: str) -> dict:
    return {"id": str(campaign.id), "name": campaign.name, "ruleset": campaign.ruleset_code,
            "rulesetLabel": RULEBOOKS[campaign.ruleset_code].label, "role": role, "catalogShared": campaign.catalog_shared}


def require_ruleset(code) -> Rulebook:
    if not isinstance(code, str) or code not in RULEBOOKS:
        raise invalid("Wähle eine verfügbare Regelversion.")
    return RULEBOOKS[code]


def list_rulesets(db: Session) -> list[dict]:
    return [
        {"code": row.code, "label": RULEBOOKS[row.code].label, "edition": row.edition, "version": row.version,
         "sourceUrl": row.source_url, "license": row.license_code}
        for row in db.scalars(select(RulesetVersion).order_by(RulesetVersion.edition, RulesetVersion.version))
        if row.code in RULEBOOKS
    ]


def list_campaigns(db: Session, user_id: UUID) -> list[dict]:
    records = db.execute(
        select(Campaign, Membership.role).join(Membership)
        .where(Membership.user_id == user_id).order_by(Campaign.name, Campaign.id),
    )
    return [campaign_view(campaign, role) for campaign, role in records]


def invitation_view(invitation: Invitation) -> dict:
    if invitation.redeemed_at:
        status = "redeemed"
    elif invitation.revoked_at:
        status = "revoked"
    elif invitation.expires_at <= now():
        status = "expired"
    else:
        status = "pending"
    return {
        "id": str(invitation.id),
        "role": invitation.role,
        "expiresAt": invitation.expires_at.isoformat(),
        "status": status,
    }


def create_invitation(db: Session, campaign_id: UUID, actor: User, role: object) -> dict:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    if role not in (Role.PLAYER, Role.SPECTATOR):
        raise invalid("Einladungen sind für Mitspielende oder Gäste möglich.")
    token = token_urlsafe(32)
    invitation = Invitation(
        campaign_id=campaign_id,
        token_digest=digest(token),
        role=role,
        created_by=actor.id,
        expires_at=now() + INVITATION_LIFETIME,
    )
    db.add(invitation)
    db.flush()
    return {**invitation_view(invitation), "token": token}


def revoke_invitation(db: Session, campaign_id: UUID, actor: User, invitation_id: UUID) -> None:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    invitation = db.scalar(
        select(Invitation).where(Invitation.id == invitation_id, Invitation.campaign_id == campaign_id)
        .with_for_update(),
    )
    if invitation is None:
        raise not_found()
    if invitation.redeemed_at is not None:
        raise VttError(409, "already_redeemed", "Die Einladung wurde bereits angenommen.")
    if invitation.revoked_at is None:
        invitation.revoked_at = now()


def get_active_invitation(db: Session, token: object, *, lock: bool = False) -> Invitation:
    if valid_token(token):
        statement = select(Invitation).where(
            Invitation.token_digest == digest(token),
            Invitation.expires_at > now(),
            Invitation.redeemed_at.is_(None),
            Invitation.revoked_at.is_(None),
        )
        invitation = db.scalar(statement.with_for_update() if lock else statement)
        if invitation is not None and invitation.expires_at > now():
            return invitation
    raise VttError(404, "invitation_unavailable", "Diese Einladung ist ungültig oder nicht mehr verfügbar.")


def preview_invitation(db: Session, token: object) -> dict:
    invitation = get_active_invitation(db, token)
    campaign = db.get(Campaign, invitation.campaign_id)
    return {"campaignName": campaign.name, "role": invitation.role, "expiresAt": invitation.expires_at.isoformat()}


def accept_invitation(db: Session, token: object, existing_user: User | None, fields: dict) -> tuple[User, UUID]:
    invitation = get_active_invitation(db, token, lock=True)
    if existing_user is None:
        user = create_user(db, fields.get("username"), fields.get("displayName"), fields.get("password"))
    else:
        user = existing_user
    membership = db.scalar(
        insert(Membership).values(campaign_id=invitation.campaign_id, user_id=user.id, role=invitation.role)
        .on_conflict_do_nothing().returning(Membership.user_id),
    )
    if membership is None:
        raise VttError(409, "already_member", "Dieses Konto gehört bereits zur Kampagne.")
    invitation.redeemed_by = user.id
    invitation.redeemed_at = now()
    return user, invitation.campaign_id


def set_character_access(
    db: Session, campaign_id: UUID, actor: User, character_id: UUID, user_id: UUID, allowed: bool,
) -> None:
    require_membership(db, campaign_id, actor.id, dm=True, lock=True)
    target = require_membership(db, campaign_id, user_id, lock=True)
    if target.role == Role.DM:
        raise invalid("Die Spielleitung hat bereits Zugriff auf alle Charaktere dieser Kampagne.")
    active = db.scalar(
        select(Character.active).where(Character.campaign_id == campaign_id, Character.id == character_id)
        .with_for_update(read=True),
    )
    if active is None:
        raise not_found()
    if allowed:
        if not active:
            raise VttError(409, "character_inactive", "Dieser Charakter ist deaktiviert.")
        db.execute(
            insert(CharacterAccess).values(campaign_id=campaign_id, character_id=character_id, user_id=user_id)
            .on_conflict_do_nothing(),
        )
    else:
        db.execute(delete(CharacterAccess).where(
            CharacterAccess.campaign_id == campaign_id,
            CharacterAccess.character_id == character_id,
            CharacterAccess.user_id == user_id,
        ))


def management_view(db: Session, campaign_id: UUID, actor: User) -> dict:
    require_membership(db, campaign_id, actor.id, dm=True)
    members = db.execute(
        select(User.id, User.display_name, User.username, Membership.role)
        .join(Membership).where(Membership.campaign_id == campaign_id).order_by(User.display_name, User.id),
    ).all()
    characters = db.execute(
        select(Character.id, Character.name).where(Character.campaign_id == campaign_id, Character.active.is_(True))
        .order_by(Character.name, Character.id),
    ).all()
    grants = db.execute(
        select(CharacterAccess.character_id, CharacterAccess.user_id)
        .where(CharacterAccess.campaign_id == campaign_id),
    ).all()
    invitations = db.scalars(
        select(Invitation).where(Invitation.campaign_id == campaign_id)
        .order_by(Invitation.expires_at.desc(), Invitation.id).limit(100),
    ).all()
    return {
        "members": [
            {"id": str(user_id), "displayName": name, "username": username, "role": role}
            for user_id, name, username, role in members
        ],
        "characters": [{"id": str(character_id), "name": name} for character_id, name in characters],
        "grants": [{"characterId": str(character_id), "userId": str(user_id)} for character_id, user_id in grants],
        "invitations": [invitation_view(invitation) for invitation in invitations],
        "itemRequests": requests_view(db, campaign_id),
    }
