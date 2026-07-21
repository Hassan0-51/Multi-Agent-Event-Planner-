from sqlalchemy import Column, Integer, String, DateTime, Text
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

Base = declarative_base()


class Meeting(Base):
    __tablename__ = "meetings"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    participants = Column(Text, nullable=False)
    date = Column(String(50), nullable=False)
    time = Column(String(50), nullable=False)
    duration = Column(String(50), default="1 hour")
    status = Column(String(50), default="scheduled")
    email_text = Column(Text, nullable=True)
    calendar_event_id = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "participants": self.participants,
            "date": self.date,
            "time": self.time,
            "duration": self.duration,
            "status": self.status,
            "email_text": self.email_text,
            "calendar_event_id": self.calendar_event_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }