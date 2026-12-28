import os
import re
import tempfile
from pathlib import Path

from sqlalchemy import insert
from sqlalchemy.engine import make_url

from tests_vtt.fixtures import create_legacy_fixture
from vtt.db import create_database
from vtt.identity import create_user
from vtt.legacy_import import activate_import
from vtt.legacy_snapshot import read_snapshot
from vtt.models import Campaign, Membership, Role, SpellDefinition


def main():
    database_url = os.environ["VTT_DATABASE_URL"]
    url = make_url(database_url)
    if url.host not in ("127.0.0.1", "localhost") or url.database != "vtt_browser":
        raise SystemExit("Browser seed needs the dedicated local vtt_browser database.")
    run = os.environ["VTT_E2E_RUN"]
    if not re.fullmatch(r"[a-z0-9]{6,12}", run):
        raise SystemExit("VTT_E2E_RUN must be a unique 6–12 character identifier.")
    factory = create_database(database_url)
    try:
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory) / "browser.sqlite"
            create_legacy_fixture(fixture)
            with factory.begin() as db:
                user = create_user(db, f"dm-{run}", "Test-Spielleitung", os.environ["VTT_E2E_PASSWORD"], is_admin=True)
                campaign = Campaign(slug=f"browser-{run}", name=f"Nebelpfad {run}", ruleset_code="legacy")
                db.add(campaign)
                db.flush()
                db.add(Membership(campaign_id=campaign.id, user_id=user.id, role=Role.DM))
                activate_import(db, read_snapshot(fixture), campaign.slug)
                db.execute(insert(SpellDefinition), [
                    {"campaign_id": campaign.id, "name": f"Testzauber {index:03d}", "level": 1}
                    for index in range(1, 86)
                ])
    finally:
        factory.kw["bind"].dispose()
    print("Synthetische Browser-Testkampagne angelegt.")


if __name__ == "__main__":
    main()
