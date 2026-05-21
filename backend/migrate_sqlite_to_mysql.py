import json
import os
import sqlite3
from datetime import datetime

from sqlalchemy import create_engine, text
from sqlalchemy.engine.url import make_url
from sqlalchemy.exc import IntegrityError

from app.db.database import DATABASE_URL, SessionLocal, engine
from app.models.models import Base, EmotionAnalysis, MusicGeneration, User, UserMBTIReport


def _parse_dt(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    s = str(value).strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1]
    try:
        return datetime.fromisoformat(s)
    except Exception:
        return None


def _parse_json(value, default):
    if value is None:
        return default
    if isinstance(value, (dict, list)):
        return value
    s = str(value).strip()
    if not s:
        return default
    try:
        return json.loads(s)
    except Exception:
        return default


def _map_task_status(value):
    try:
        iv = int(value)
    except Exception:
        iv = None
    mapping = {0: "pending", 1: "processing", 2: "completed", 3: "failed"}
    if iv in mapping:
        return mapping[iv]
    if value is None:
        return "pending"
    return str(value)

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

def main() -> None:
    sqlite_path = os.path.join(os.path.dirname(__file__), "music_gen.db")
    if not os.path.exists(sqlite_path):
        raise SystemExit(f"SQLite DB not found: {sqlite_path}")

    _ensure_database_exists()
    Base.metadata.create_all(bind=engine)

    src = sqlite3.connect(sqlite_path)
    src.row_factory = sqlite3.Row
    cur = src.cursor()

    def rows(sql: str):
        cur.execute(sql)
        return cur.fetchall()

    db = SessionLocal()
    try:
        user_rows = rows(
            "SELECT id, username, email, password_hash, mbti_type, created_at FROM sys_users ORDER BY id"
        )
        for r in user_rows:
            user = User(
                id=int(r["id"]),
                username=r["username"],
                email=str(r["email"]).lower(),
                password_hash=r["password_hash"],
                mbti_type=r["mbti_type"] or "未知",
                created_at=_parse_dt(r["created_at"]) or datetime.utcnow(),
            )
            try:
                db.merge(user)
                db.commit()
            except IntegrityError:
                db.rollback()
                existing = db.query(User).filter(User.email == user.email).first()
                if existing:
                    existing.username = user.username
                    existing.password_hash = user.password_hash
                    existing.mbti_type = user.mbti_type
                    db.commit()

        gen_rows = rows(
            "SELECT id, task_id, user_id, prompt_text, vocal_url, accomp_url, task_status, created_at "
            "FROM music_generations ORDER BY id"
        )
        for r in gen_rows:
            task_id = r["task_id"]
            if not task_id:
                continue

            audio_url = r["vocal_url"] or r["accomp_url"]
            gen = MusicGeneration(
                id=int(r["id"]),
                task_id=str(task_id),
                user_id=int(r["user_id"]),
                target_valence=0.5,
                target_arousal=0.5,
                prompt_text=r["prompt_text"],
                audio_url=audio_url,
                task_status=_map_task_status(r["task_status"]),
                created_at=_parse_dt(r["created_at"]) or datetime.utcnow(),
                completed_at=_parse_dt(r["created_at"]) if _map_task_status(r["task_status"]) == "completed" else None,
            )
            try:
                db.merge(gen)
                db.commit()
            except IntegrityError:
                db.rollback()

        analysis_rows = rows(
            "SELECT id, user_id, generation_id, audio_source_url, valence_score, arousal_score, emotion_label, created_at "
            "FROM emotion_analyses ORDER BY id"
        )
        for r in analysis_rows:
            analysis = EmotionAnalysis(
                id=int(r["id"]),
                user_id=int(r["user_id"]),
                generation_id=int(r["generation_id"]) if r["generation_id"] is not None else None,
                audio_source_url=r["audio_source_url"],
                valence_score=float(r["valence_score"]),
                arousal_score=float(r["arousal_score"]),
                emotion_label=r["emotion_label"],
                created_at=_parse_dt(r["created_at"]) or datetime.utcnow(),
            )
            try:
                db.merge(analysis)
                db.commit()
            except IntegrityError:
                db.rollback()

        report_rows = rows(
            "SELECT id, user_id, report_week, calculated_mbti, emotion_trajectory, created_at "
            "FROM user_mbti_reports ORDER BY id"
        )
        for r in report_rows:
            report = UserMBTIReport(
                id=int(r["id"]),
                user_id=int(r["user_id"]),
                report_cycle=r["report_week"],
                calculated_mbti=r["calculated_mbti"],
                emotion_trajectory=_parse_json(r["emotion_trajectory"], []),
                created_at=_parse_dt(r["created_at"]) or datetime.utcnow(),
            )
            try:
                db.merge(report)
                db.commit()
            except IntegrityError:
                db.rollback()

        print("Migration finished.")
    finally:
        db.close()
        src.close()


if __name__ == "__main__":
    main()
