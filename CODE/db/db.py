from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.engine.url import make_url
from config import Config


def _ensure_database_exists(uri: str) -> None:
	"""Ensure the target database exists on the server. If missing, create it.

	Connects to the server's maintenance DB (postgres) and creates the target
	database using an AUTOCOMMIT connection when needed.
	"""
	url = make_url(uri)
	target_db = url.database
	if not target_db:
		return

	# Connect to the server maintenance DB to create the database if required
	master_url = url.set(database="postgres")
	master_engine = create_engine(master_url, isolation_level="AUTOCOMMIT", future=True)
	try:
		with master_engine.connect() as conn:
			r = conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :d"), {"d": target_db})
			exists = r.scalar() is not None
			if not exists:
				conn.execute(text(f'CREATE DATABASE "{target_db}"'))
	finally:
		master_engine.dispose()


# Ensure DB exists before creating an engine that targets it
_ensure_database_exists(Config.SQLALCHEMY_DATABASE_URI)

engine = create_engine(Config.SQLALCHEMY_DATABASE_URI, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()
