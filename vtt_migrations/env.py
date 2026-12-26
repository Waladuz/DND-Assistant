import os

from alembic import context

from vtt.db import create_database
from vtt.models import Base

database_url = os.environ.get("VTT_DATABASE_URL")
if not database_url:
    raise SystemExit("VTT_DATABASE_URL muss gesetzt sein.")

if context.is_offline_mode():
    context.configure(url=database_url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_database(database_url).kw["bind"]
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=Base.metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
