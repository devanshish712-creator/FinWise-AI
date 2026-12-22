"""Database engine and session lifecycle management."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from finwise.data.models import Base


class Database:
    """Owns the SQLAlchemy engine and transaction-scoped sessions."""

    def __init__(self, url: str = "sqlite:///finwise.db") -> None:
        engine_options: dict[str, object] = {}
        if url.startswith("sqlite"):
            engine_options["connect_args"] = {"check_same_thread": False}
        self.engine = create_engine(url, **engine_options)
        if url.startswith("sqlite"):
            event.listen(self.engine, "connect", _enable_sqlite_foreign_keys)
        self._session_factory = sessionmaker(
            bind=self.engine,
            class_=Session,
            expire_on_commit=False,
        )

    def create_schema(self) -> None:
        """Create tables for development and tests."""
        Base.metadata.create_all(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Yield a session and commit on success or roll back on failure."""
        with self._session_factory.begin() as session:
            yield session

    def dispose(self) -> None:
        """Release pooled database connections."""
        self.engine.dispose()


def _enable_sqlite_foreign_keys(
    dbapi_connection: object, connection_record: object
) -> None:
    del connection_record
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
