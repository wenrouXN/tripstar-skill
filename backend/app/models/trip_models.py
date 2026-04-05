"""Database models for TripStar using SQLAlchemy 2.0"""

import uuid
from datetime import datetime
from enum import Enum as PyEnum
from typing import List, Optional

from sqlalchemy import (
    String,
    Text,
    Integer,
    Float,
    DateTime,
    ForeignKey,
    JSON,
    Enum,
    Boolean,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from backend.app.db.database import Base


class SessionStatus(str, PyEnum):
    """Session status enumeration"""

    CREATED = "created"
    PLANNING = "planning"
    WAITING_FOR_WEATHER = "waiting_for_weather"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskStatus(str, PyEnum):
    """Task status enumeration"""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class MessageRole(str, PyEnum):
    """Chat message role enumeration"""

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class TripSession(Base):
    """Trip planning session table"""

    __tablename__ = "trip_sessions"
    __table_args__ = {'extend_existing': True}

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Request parameters
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    start_date: Mapped[str] = mapped_column(String(10), nullable=False)
    end_date: Mapped[str] = mapped_column(String(10), nullable=False)
    travel_days: Mapped[int] = mapped_column(Integer, nullable=False)
    transportation: Mapped[str] = mapped_column(String(50), nullable=False)
    accommodation: Mapped[str] = mapped_column(String(50), nullable=False)
    preferences: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    free_text_input: Mapped[Optional[str]] = mapped_column(Text, default="")

    # Status
    status: Mapped[SessionStatus] = mapped_column(
        Enum(SessionStatus), default=SessionStatus.CREATED
    )
    progress: Mapped[int] = mapped_column(Integer, default=0)  # 0-100
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extra_data: Mapped[Optional[dict]] = mapped_column(JSON, default=dict)

    # Relationships
    tasks: Mapped[List["TripTask"]] = relationship(
        "TripTask", back_populates="session", cascade="all, delete-orphan"
    )
    plan: Mapped[Optional["TripPlan"]] = relationship(
        "TripPlan",
        back_populates="session",
        uselist=False,
        cascade="all, delete-orphan",
    )
    messages: Mapped[List["TripChatMessage"]] = relationship(
        "TripChatMessage", back_populates="session", cascade="all, delete-orphan"
    )


class TripTask(Base):
    """Trip planning task table for tracking individual steps"""

    __tablename__ = "trip_tasks"
    __table_args__ = {'extend_existing': True}

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trip_sessions.id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Task details
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[TaskStatus] = mapped_column(
        Enum(TaskStatus), default=TaskStatus.PENDING
    )
    progress: Mapped[int] = mapped_column(Integer, default=0)  # 0-100

    # Task results
    result_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationship
    session: Mapped["TripSession"] = relationship("TripSession", back_populates="tasks")


class TripPlan(Base):
    """Trip planning result table"""

    __tablename__ = "trip_plans"
    __table_args__ = {'extend_existing': True}

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    session_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("trip_sessions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Plan data (stored as JSON for flexibility)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    start_date: Mapped[str] = mapped_column(String(10), nullable=False)
    end_date: Mapped[str] = mapped_column(String(10), nullable=False)
    days_data: Mapped[list] = mapped_column(JSON, default=list)  # List of DayPlan
    weather_info: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    overall_suggestions: Mapped[str] = mapped_column(Text, default="")
    budget: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Knowledge graph data
    graph_nodes: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    graph_edges: Mapped[Optional[list]] = mapped_column(JSON, default=list)
    graph_categories: Mapped[Optional[list]] = mapped_column(JSON, default=list)

    # Relationship
    session: Mapped["TripSession"] = relationship("TripSession", back_populates="plan")


class TripChatMessage(Base):
    """Chat message history table"""

    __tablename__ = "trip_chat_messages"
    __table_args__ = {'extend_existing': True}

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("trip_sessions.id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Message content
    role: Mapped[MessageRole] = mapped_column(Enum(MessageRole), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)

    # Optional metadata
    message_metadata: Mapped[Optional[dict]] = mapped_column(
        "metadata", JSON, nullable=True
    )

    # Relationship
    session: Mapped["TripSession"] = relationship(
        "TripSession", back_populates="messages"
    )
