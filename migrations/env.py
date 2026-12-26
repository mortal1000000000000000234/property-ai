from alembic import context

from mock_platform.database import engine_for
from mock_platform.models import metadata

engine = engine_for(owner=True)
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
