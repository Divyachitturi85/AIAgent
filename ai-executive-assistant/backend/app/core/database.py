from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

# ----------------------------------------------------------------
# Database URL — auto-convert postgresql+asyncpg → sqlite+aiosqlite
# for local dev without PostgreSQL
# ----------------------------------------------------------------
_db_url = settings.DATABASE_URL
if _db_url.startswith("postgresql"):
    # Try to detect if postgres is actually reachable; if not, fall back to SQLite
    import socket as _socket
    try:
        # Quick TCP probe to check if postgres is up
        _host = "localhost"
        _port = 5432
        s = _socket.create_connection((_host, _port), timeout=1)
        s.close()
        _USING_SQLITE = False
    except (OSError, ConnectionRefusedError):
        logger.warning("⚠️  PostgreSQL not reachable — falling back to SQLite for development")
        _db_url = "sqlite+aiosqlite:///./ai_assistant_dev.db"
        _USING_SQLITE = True
else:
    _USING_SQLITE = _db_url.startswith("sqlite")

# Engine kwargs differ between postgres and sqlite
_engine_kwargs = {
    "echo": settings.DEBUG,
    "pool_pre_ping": True,
}
if not _USING_SQLITE:
    _engine_kwargs["pool_size"] = settings.DATABASE_POOL_SIZE
    _engine_kwargs["max_overflow"] = settings.DATABASE_MAX_OVERFLOW
else:
    # SQLite doesn't support pool_size / max_overflow; also needs check_same_thread=False
    _engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_async_engine(_db_url, **_engine_kwargs)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    pass


async def get_db():
    """FastAPI dependency for DB sessions."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def create_tables():
    """Create all tables (for development; use Alembic for production)."""
    try:
        async with engine.begin() as conn:
            from app.models import user, email, contact, task, notification  # noqa: F401
            await conn.run_sync(Base.metadata.create_all)
        logger.info(f"✅ Database tables created ({'SQLite' if _USING_SQLITE else 'PostgreSQL'})")
    except Exception as e:
        logger.error(f"❌ Failed to create tables: {e}")
        raise


async def drop_tables():
    """Drop all tables (use with caution)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    logger.warning("All database tables dropped")
