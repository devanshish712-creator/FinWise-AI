"""SQLAlchemy persistence models for profiles, scenarios, and results."""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

MONEY = Numeric(14, 2)
RATE = Numeric(8, 4)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class UserAccountRecord(Base):
    __tablename__ = "user_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    password_salt: Mapped[str] = mapped_column(String(64))
    password_hash: Mapped[str] = mapped_column(String(128))
    display_name: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class ProfileRecord(Base):
    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120))
    persona_type: Mapped[str] = mapped_column(String(40), default="user")
    synthetic_gender: Mapped[str | None] = mapped_column(String(40), nullable=True)
    city_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    current_savings: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )

    income_sources: Mapped[list["IncomeSourceRecord"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", lazy="selectin"
    )
    expenses: Mapped[list["ExpenseRecord"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", lazy="selectin"
    )
    commitments: Mapped[list["CommitmentRecord"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", lazy="selectin"
    )
    goals: Mapped[list["GoalRecord"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", lazy="selectin"
    )
    history: Mapped[list["MonthlyHistoryRecord"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan", lazy="selectin"
    )
    scenarios: Mapped[list["ScenarioRecord"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )


class IncomeSourceRecord(Base):
    __tablename__ = "income_sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    monthly_amount: Mapped[Decimal] = mapped_column(MONEY)
    profile: Mapped[ProfileRecord] = relationship(back_populates="income_sources")


class ExpenseRecord(Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    category: Mapped[str] = mapped_column(String(100))
    monthly_amount: Mapped[Decimal] = mapped_column(MONEY)
    is_fixed: Mapped[bool] = mapped_column(Boolean, default=False)
    is_essential: Mapped[bool] = mapped_column(Boolean, default=True)
    profile: Mapped[ProfileRecord] = relationship(back_populates="expenses")


class CommitmentRecord(Base):
    __tablename__ = "commitments"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(20))
    monthly_amount: Mapped[Decimal] = mapped_column(MONEY)
    remaining_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    principal: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    annual_rate_percent: Mapped[Decimal | None] = mapped_column(RATE, nullable=True)
    profile: Mapped[ProfileRecord] = relationship(back_populates="commitments")


class GoalRecord(Base):
    __tablename__ = "goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    target_amount: Mapped[Decimal] = mapped_column(MONEY)
    current_amount: Mapped[Decimal] = mapped_column(MONEY)
    monthly_contribution: Mapped[Decimal] = mapped_column(MONEY)
    priority: Mapped[int] = mapped_column(Integer, default=1)
    deadline_month: Mapped[int | None] = mapped_column(Integer, nullable=True)
    profile: Mapped[ProfileRecord] = relationship(back_populates="goals")


class MonthlyHistoryRecord(Base):
    __tablename__ = "monthly_history"
    __table_args__ = (
        UniqueConstraint(
            "profile_id",
            "record_date",
            "kind",
            "category",
            name="uq_history_profile_date_kind_category",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    record_date: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String(20))
    category: Mapped[str] = mapped_column(String(100))
    amount: Mapped[Decimal] = mapped_column(MONEY)
    profile: Mapped[ProfileRecord] = relationship(back_populates="history")


class ScenarioRecord(Base):
    __tablename__ = "scenarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    scenario_type: Mapped[str] = mapped_column(String(40))
    amount: Mapped[Decimal] = mapped_column(MONEY)
    annual_rate_percent: Mapped[Decimal | None] = mapped_column(RATE, nullable=True)
    tenure_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    delay_months: Mapped[int] = mapped_column(Integer, default=3)
    include_what_ifs: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )

    profile: Mapped[ProfileRecord] = relationship(back_populates="scenarios")
    runs: Mapped[list["ScenarioRunRecord"]] = relationship(
        back_populates="scenario", cascade="all, delete-orphan"
    )


class ScenarioRunRecord(Base):
    __tablename__ = "scenario_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_id: Mapped[int] = mapped_column(
        ForeignKey("scenarios.id", ondelete="CASCADE"), index=True
    )
    variant: Mapped[str] = mapped_column(String(40))
    horizon_months: Mapped[int] = mapped_column(Integer)
    first_negative_balance_month: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    minimum_balance: Mapped[Decimal] = mapped_column(MONEY)
    total_interest_paid: Mapped[Decimal] = mapped_column(MONEY)
    goal_delays: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )

    scenario: Mapped[ScenarioRecord] = relationship(back_populates="runs")
    monthly_results: Mapped[list["MonthlyResultRecord"]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="MonthlyResultRecord.month_index",
    )


class MonthlyResultRecord(Base):
    __tablename__ = "monthly_results"
    __table_args__ = (
        UniqueConstraint("run_id", "month_index", name="uq_result_run_month"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("scenario_runs.id", ondelete="CASCADE"), index=True
    )
    month_index: Mapped[int] = mapped_column(Integer)
    income: Mapped[Decimal] = mapped_column(MONEY)
    living_expenses: Mapped[Decimal] = mapped_column(MONEY)
    commitment_payments: Mapped[Decimal] = mapped_column(MONEY)
    decision_outflow: Mapped[Decimal] = mapped_column(MONEY)
    goal_contributions: Mapped[Decimal] = mapped_column(MONEY)
    closing_balance: Mapped[Decimal] = mapped_column(MONEY)
    goal_progress: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)

    run: Mapped[ScenarioRunRecord] = relationship(back_populates="monthly_results")
