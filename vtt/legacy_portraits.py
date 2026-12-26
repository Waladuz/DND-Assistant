from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from .errors import VttError
from .legacy_snapshot import legacy_media_path
from .map_images import MAX_UPLOAD, decode_portrait
from .maps import bump_map_revisions_for_portraits
from .models import Character, ImportRun, LegacyRow, Monster, TokenPortrait


def activate_staged_portraits(db: Session, campaign_id: UUID, run_id: UUID, media_root: Path) -> dict:
    if db.scalar(select(ImportRun.id).where(ImportRun.id == run_id, ImportRun.campaign_id == campaign_id)) is None:
        raise ValueError("The import run does not belong to this campaign.")
    root = media_root.resolve()
    existing = set(db.execute(select(TokenPortrait.character_id, TokenPortrait.monster_id).where(
        TokenPortrait.campaign_id == campaign_id,
    )).tuples())
    report = {"characterPortraitsAdded": 0, "monsterPortraitsAdded": 0, "unavailablePortraits": 0}
    portraits = []
    for model, source_table, source_join, directory, extension, report_key in (
        (Character, "character", LegacyRow.target_id == Character.id, "images", ".png", "characterPortraitsAdded"),
        (Monster, "enemies", LegacyRow.ordinal == Monster.legacy_ordinal, "enemy", "", "monsterPortraitsAdded"),
    ):
        rows = db.execute(select(model.id, LegacyRow.payload["portrait_id"]).join_from(model, LegacyRow, source_join)
                          .where(model.campaign_id == campaign_id, LegacyRow.run_id == run_id,
                                 LegacyRow.source_table == source_table))
        for subject_id, reference in rows:
            character_id, monster_id = (subject_id, None) if model is Character else (None, subject_id)
            if (character_id, monster_id) in existing:
                continue
            path = legacy_media_path(root, directory, reference, extension)
            if path is None:
                report["unavailablePortraits"] += 1
                continue
            try:
                with path.open("rb") as source:
                    raster = decode_portrait(source.read(MAX_UPLOAD + 1))
            except (OSError, VttError):
                report["unavailablePortraits"] += 1
                continue
            portraits.append(TokenPortrait(campaign_id=campaign_id, character_id=character_id, monster_id=monster_id,
                                           data=raster.data))
            report[report_key] += 1
    if portraits:
        db.add_all(portraits)
        db.flush()
        bump_map_revisions_for_portraits(db, campaign_id, [portrait.id for portrait in portraits])
    return report
