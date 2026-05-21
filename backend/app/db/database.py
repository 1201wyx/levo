from sqlalchemy import create_engine, text
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import sessionmaker

DATABASE_URL = "mysql+pymysql://levo:123456@127.0.0.1:3306/music_gen?charset=utf8mb4"


def _ensure_database_exists() -> None:
    url = make_url(DATABASE_URL)
    db_name = url.database
    if not db_name:
        return

    server_url = url.set(database=None)
    server_engine = create_engine(server_url, pool_pre_ping=True, pool_recycle=3600)
    try:
        with server_engine.begin() as conn:
            conn.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
    finally:
        server_engine.dispose()


_ensure_database_exists()

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
