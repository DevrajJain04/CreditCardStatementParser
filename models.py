from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    password: Mapped[str] = mapped_column(String, nullable=False)

    statements: Mapped[list["StatementData"]] = relationship(
        "StatementData",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return f"User(id={self.id!r}, email={self.email!r})"


class StatementData(Base):
    __tablename__ = "statement_data"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    issuer: Mapped[str] = mapped_column(String, nullable=False)
    card_last_4: Mapped[str] = mapped_column(String, nullable=False)
    statement_period: Mapped[str] = mapped_column(String, nullable=False)
    payment_due_date: Mapped[str] = mapped_column(String, nullable=False)
    total_balance: Mapped[str] = mapped_column(String, nullable=False)
    minimum_due: Mapped[str] = mapped_column(String, nullable=True)
    source: Mapped[str] = mapped_column(String, default="regex", nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False
    )

    user: Mapped[User] = relationship("User", back_populates="statements")

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return f"StatementData(id={self.id!r}, issuer={self.issuer!r})"


class StatementPayload(BaseModel):
    issuer: str
    card_last_4: str = Field(..., min_length=4, max_length=4)
    statement_period: str
    payment_due_date: str
    total_balance: str
    minimum_due: Optional[str] = None
    source: str = "regex"


class StatementResponse(StatementPayload):
    id: int
    uploaded_at: datetime

    class Config:
        from_attributes = True


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    statements: list[StatementResponse] = []

    class Config:
        from_attributes = True
