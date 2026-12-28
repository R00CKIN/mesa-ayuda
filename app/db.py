from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

def session_factory(url):
    engine = create_engine(url, pool_pre_ping=True)
    if engine.dialect.name == "sqlite":
        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
    return sessionmaker(engine, expire_on_commit=False)

def serialize(db):
    # Transaction-wide mutex for identity state transitions; excludes read-only static traffic.
    if db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(59124017)"))
