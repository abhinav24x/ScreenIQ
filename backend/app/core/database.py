from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str):
    return create_engine(url, connect_args={"check_same_thread": False} if url.startswith("sqlite:") else {})


engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def initialize_database():
    Base.metadata.create_all(bind=engine)
    # Add the grouped answer fields to databases created during early Stage 2 development.
    if engine.dialect.name == "sqlite" and "fields" not in {c["name"] for c in inspect(engine).get_columns("questions")}:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE questions ADD COLUMN fields JSON NOT NULL DEFAULT '[]'"))


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session
