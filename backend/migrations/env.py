from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import settings
from app.db.base import Base
from app.modules.auth import models  # noqa: F401
from app.modules.cases import models as case_models  # noqa: F401

# Import feature models here once their schemas have been approved.
target_metadata = Base.metadata
if not settings.database_url:
    raise RuntimeError("Set DATABASE_URL in backend/.env before running migrations.")

if context.is_offline_mode():
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(settings.database_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
