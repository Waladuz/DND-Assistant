from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from .errors import VttError
from .legacy_encounters import clean_text
from .map_images import MAX_UPLOAD, decode_map
from .maps import create_board
from .models import BattleMap, Encounter, LegacyRow

LEGACY_CANVAS_SIZE = 800


def activate_staged_maps(db: Session, campaign_id: UUID, run_id: UUID, media_root: Path) -> dict:
    root = media_root.resolve()
    directory = (root / "maps").resolve()
    existing = set(db.scalars(select(BattleMap.legacy_ordinal).where(
        BattleMap.campaign_id == campaign_id, BattleMap.legacy_ordinal.is_not(None),
    )))
    encounters = dict(db.execute(select(Encounter.legacy_ordinal, Encounter.id).where(
        Encounter.campaign_id == campaign_id, Encounter.legacy_ordinal.is_not(None),
    )).tuples().all())
    report = {"mapsAdded": 0, "tokensAdded": 0, "unavailableImages": 0}
    for row in db.scalars(select(LegacyRow).where(LegacyRow.run_id == run_id, LegacyRow.source_table == "maps")
                          .order_by(LegacyRow.ordinal)):
        if row.ordinal in existing:
            continue
        filename = clean_text(row.payload.get("image_name"), 250)
        if not filename or not directory.is_relative_to(root) or any(c in filename for c in ("/", "\\", ":")):
            report["unavailableImages"] += 1
            continue
        name = clean_text(row.payload.get("map_name"), 120) or Path(filename).stem[:120] or f"Legacy-Karte {row.ordinal}"
        try:
            image = (directory / filename).resolve()
            if not image.is_relative_to(directory) or not image.is_file():
                raise OSError()
            with image.open("rb") as source:
                raster = decode_map(source.read(MAX_UPLOAD + 1))
        except (OSError, VttError):
            report["unavailableImages"] += 1
            continue
        interval = row.payload.get("grid_interval")
        if type(interval) is not int or interval <= 0:
            interval = 40
        _, placed = create_board(
            db, campaign_id, uuid4(), name, raster,
            cell_width=max(4, min(512, round(interval * raster.width / LEGACY_CANVAS_SIZE))),
            cell_height=max(4, min(512, round(interval * raster.height / LEGACY_CANVAS_SIZE))),
            encounter_id=encounters.get(row.ordinal), legacy_ordinal=row.ordinal,
        )
        report["mapsAdded"] += 1
        report["tokensAdded"] += placed
    return report
