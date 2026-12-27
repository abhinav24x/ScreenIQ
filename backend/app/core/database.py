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
    if "is_demo" not in {c["name"] for c in inspect(engine).get_columns("jobs")}:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE jobs ADD COLUMN is_demo BOOLEAN NOT NULL DEFAULT FALSE"))
    # Tag earlier Larkfield fixtures so existing demo candidates are separated too.
    with engine.begin() as connection:
        connection.execute(text(
            "UPDATE jobs SET is_demo = TRUE WHERE brief LIKE :marker AND is_demo = FALSE"
        ), {"marker": "%40 openings in Singapore. Must have 2 years of customer service, actually 1 is ok if they've worked in a bank.%"})
    # Add the grouped answer fields to databases created during early Stage 2 development.
    if engine.dialect.name == "sqlite" and "fields" not in {c["name"] for c in inspect(engine).get_columns("questions")}:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE questions ADD COLUMN fields JSON NOT NULL DEFAULT '[]'"))


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session
