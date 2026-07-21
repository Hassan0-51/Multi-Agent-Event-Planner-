from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
from contextlib import contextmanager
from typing import Generator
import os

from database.models import Base, Meeting

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./database/meeting.db")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
    poolclass=StaticPool if "sqlite" in DATABASE_URL else None,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


class DatabaseAgent:
    def __init__(self):
        init_db()
        self._init_memory_tables()

    def _init_memory_tables(self):
        with engine.begin() as conn:
            conn.exec_driver_sql(
                """
                CREATE TABLE IF NOT EXISTS participant_preferences (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    participant_name TEXT NOT NULL UNIQUE,
                    preferred_time TEXT,
                    updated_at TEXT
                )
                """
            )

    def save_meeting(
        self,
        title: str,
        participants: list,
        date: str,
        time: str,
        duration: str = "1 hour",
        status: str = "scheduled",
        email_text: str = None,
        calendar_event_id: str = None,
    ) -> dict:
        with get_db_session() as db:
            meeting = Meeting(
                title=title,
                participants=",".join(participants),
                date=date,
                time=time,
                duration=duration,
                status=status,
                email_text=email_text,
                calendar_event_id=calendar_event_id,
            )
            db.add(meeting)
            db.flush()
            db.refresh(meeting)
            return meeting.to_dict()

    def get_meeting(self, meeting_id: int) -> dict:
        with get_db_session() as db:
            meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
            return meeting.to_dict() if meeting else None

    def get_all_meetings(self) -> list:
        with get_db_session() as db:
            meetings = db.query(Meeting).order_by(Meeting.created_at.desc()).all()
            return [m.to_dict() for m in meetings]

    def update_meeting(self, meeting_id: int, **kwargs) -> dict:
        with get_db_session() as db:
            meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
            if meeting:
                for key, value in kwargs.items():
                    if hasattr(meeting, key):
                        setattr(meeting, key, value)
                db.flush()
                db.refresh(meeting)
                return meeting.to_dict()
            return None

    def delete_meeting(self, meeting_id: int) -> bool:
        with get_db_session() as db:
            meeting = db.query(Meeting).filter(Meeting.id == meeting_id).first()
            if meeting:
                db.delete(meeting)
                return True
            return False

    def upsert_participant_preference(self, participant_name: str, preferred_time: str = "15:00") -> None:
        normalized = (participant_name or "").strip().lower()
        if not normalized:
            return
        with engine.begin() as conn:
            conn.exec_driver_sql(
                """
                INSERT INTO participant_preferences (participant_name, preferred_time, updated_at)
                VALUES (?, ?, datetime('now'))
                ON CONFLICT(participant_name)
                DO UPDATE SET preferred_time=excluded.preferred_time, updated_at=datetime('now')
                """,
                (normalized, preferred_time),
            )

    def get_participant_preferences(self, participants: list) -> dict:
        if not participants:
            return {}
        normalized = [p.strip().lower() for p in participants if p and p.strip()]
        if not normalized:
            return {}
        placeholders = ",".join(["?"] * len(normalized))
        query = (
            "SELECT participant_name, preferred_time, updated_at "
            f"FROM participant_preferences WHERE participant_name IN ({placeholders})"
        )
        with engine.begin() as conn:
            result = conn.exec_driver_sql(query, tuple(normalized)).fetchall()
        return {
            row[0]: {
                "preferred_time": row[1],
                "updated_at": row[2],
            }
            for row in result
        }