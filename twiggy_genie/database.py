"""Lazy database setup: creating the app never connects or initializes the database."""

from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from twiggy_genie.models import Base


class Database:
    def __init__(self, connection_string: str, *, testing: bool = False):
        try:
            url = make_url(connection_string)
            postgres = url.get_backend_name() in {"postgres", "postgresql"}
            if postgres:
                url = url.set(drivername="postgresql+psycopg")
                if url.query.get("sslmode") in {"disable", "allow", "prefer"}:
                    raise ValueError("Postgres requires TLS")
                url = url.update_query_dict({"sslmode": url.query.get("sslmode", "require")})
                self.engine = create_engine(
                    url, pool_pre_ping=True, pool_size=2, max_overflow=2,
                    connect_args={"connect_timeout": 10}, hide_parameters=True,
                )
            elif testing and url.get_backend_name() == "sqlite":
                self.engine = create_engine(
                    url, connect_args={"check_same_thread": False}, hide_parameters=True,
                )

                @event.listens_for(self.engine, "connect")
                def enable_foreign_keys(connection, record):
                    connection.execute("PRAGMA foreign_keys=ON")
            else:
                raise ValueError("Postgres required outside tests")
        except Exception:
            message = "Invalid database configuration; connection details withheld"
            raise ValueError(message) from None
        self.sessions = sessionmaker(self.engine, expire_on_commit=False)

    @contextmanager
    def transaction(self):
        with self.sessions.begin() as session:
            yield session

    def create_schema(self) -> None:
        Base.metadata.create_all(self.engine)

    def session(self) -> Session:
        return self.sessions()

    def dispose(self) -> None:
        self.engine.dispose()
