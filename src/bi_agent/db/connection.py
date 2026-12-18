from sqlalchemy import create_engine, text

from bi_agent.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)


def check_connection() -> bool:
    """Return True if the database answers a simple test query."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False