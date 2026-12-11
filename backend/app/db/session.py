from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings


@lru_cache
def session_factory():
    if not settings.database_url:
        raise RuntimeError("Configure DATABASE_URL before using database sessions.")
    engine = create_engine(settings.database_url, pool_pre_ping=True)
    return sessionmaker(bind=engine, expire_on_commit=False)


def get_session():
    with session_factory()() as session:
        yield session
