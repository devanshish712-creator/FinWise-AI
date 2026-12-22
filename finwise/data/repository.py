"""Persistence operations mapping core types to SQLAlchemy records."""

import hashlib
import secrets
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from finwise.core.models import (
    CommitmentKind,
    Expense,
    FinancialProfile,
    Goal,
    IncomeSource,
    RecurringCommitment,
    Scenario,
    ScenarioType,
)
from finwise.core.simulation import (
    GoalDelay,
    MonthlyResult,
    ScenarioResult,
)
from finwise.data.database import Database
from finwise.data.history import HistoryKind, MonthlyHistoryEntry
from finwise.data.models import (
    CommitmentRecord,
    ExpenseRecord,
    GoalRecord,
    IncomeSourceRecord,
    MonthlyHistoryRecord,
    MonthlyResultRecord,
    ProfileRecord,
    ScenarioRecord,
    ScenarioRunRecord,
    UserAccountRecord,
)


@dataclass(frozen=True)
class ProfileSummary:
    id: int
    display_name: str
    persona_type: str
    city_type: str | None


@dataclass(frozen=True)
class ScenarioRunSummary:
    id: int
    scenario_id: int
    scenario_type: str
    amount: Decimal
    variant: str
    horizon_months: int
    minimum_balance: Decimal
    first_negative_balance_month: int | None
    total_interest_paid: Decimal


class FinanceRepository:
    """Persists profiles, synthetic history, scenarios, and calculated runs."""

    def __init__(self, database: Database) -> None:
        self.database = database

    def create_user(
        self,
        username: str,
        password: str,
        display_name: str,
    ) -> int:
        username = username.strip().lower()
        display_name = display_name.strip()
        if len(username) < 3:
            raise ValueError("Username must be at least 3 characters.")
        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters.")
        if not display_name:
            raise ValueError("Display name cannot be empty.")

        salt = secrets.token_hex(16)
        password_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            600_000,
        ).hex()
        record = UserAccountRecord(
            username=username,
            password_salt=salt,
            password_hash=password_hash,
            display_name=display_name,
        )
        with self.database.session() as session:
            if session.scalar(
                select(UserAccountRecord).where(
                    UserAccountRecord.username == username
                )
            ):
                raise ValueError("That username is already in use.")
            session.add(record)
            session.flush()
            return record.id

    def authenticate_user(
        self,
        username: str,
        password: str,
    ) -> tuple[int, str] | None:
        username = username.strip().lower()
        with self.database.session() as session:
            record = session.scalar(
                select(UserAccountRecord).where(
                    UserAccountRecord.username == username
                )
            )
            if record is None:
                return None
            candidate = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                record.password_salt.encode("utf-8"),
                600_000,
            ).hex()
            if not secrets.compare_digest(candidate, record.password_hash):
                return None
            return record.id, record.display_name

    def save_profile(
        self,
        profile: FinancialProfile,
        display_name: str,
        persona_type: str = "user",
        synthetic_gender: str | None = None,
        city_type: str | None = None,
        history: tuple[MonthlyHistoryEntry, ...] = (),
    ) -> int:
        if not display_name.strip():
            raise ValueError("display_name cannot be empty")
        record = ProfileRecord(
            display_name=display_name,
            persona_type=persona_type,
            synthetic_gender=synthetic_gender,
            city_type=city_type,
            current_savings=profile.current_savings,
            income_sources=[
                IncomeSourceRecord(
                    name=item.name,
                    monthly_amount=item.monthly_amount,
                )
                for item in profile.income_sources
            ],
            expenses=[
                ExpenseRecord(
                    category=item.category,
                    monthly_amount=item.monthly_amount,
                    is_fixed=item.is_fixed,
                    is_essential=item.is_essential,
                )
                for item in profile.expenses
            ],
            commitments=[
                CommitmentRecord(
                    name=item.name,
                    kind=item.kind.value,
                    monthly_amount=item.monthly_amount,
                    remaining_months=item.remaining_months,
                    principal=item.principal,
                    annual_rate_percent=item.annual_rate_percent,
                )
                for item in profile.commitments
            ],
            goals=[
                GoalRecord(
                    name=item.name,
                    target_amount=item.target_amount,
                    current_amount=item.current_amount,
                    monthly_contribution=item.monthly_contribution,
                    priority=item.priority,
                    deadline_month=item.deadline_month,
                )
                for item in profile.goals
            ],
            history=[
                MonthlyHistoryRecord(
                    record_date=item.record_date,
                    kind=item.kind.value,
                    category=item.category,
                    amount=item.amount,
                )
                for item in history
            ],
        )
        with self.database.session() as session:
            session.add(record)
            session.flush()
            return record.id

    def get_profile(self, profile_id: int) -> FinancialProfile | None:
        with self.database.session() as session:
            record = session.scalar(
                select(ProfileRecord)
                .where(ProfileRecord.id == profile_id)
                .options(
                    selectinload(ProfileRecord.income_sources),
                    selectinload(ProfileRecord.expenses),
                    selectinload(ProfileRecord.commitments),
                    selectinload(ProfileRecord.goals),
                )
            )
            if record is None:
                return None
            return FinancialProfile(
                income_sources=tuple(
                    IncomeSource(item.name, item.monthly_amount)
                    for item in record.income_sources
                ),
                expenses=tuple(
                    Expense(
                        item.category,
                        item.monthly_amount,
                        item.is_fixed,
                        item.is_essential,
                    )
                    for item in record.expenses
                ),
                commitments=tuple(
                    RecurringCommitment(
                        name=item.name,
                        kind=CommitmentKind(item.kind),
                        monthly_amount=item.monthly_amount,
                        remaining_months=item.remaining_months,
                        principal=item.principal,
                        annual_rate_percent=item.annual_rate_percent,
                    )
                    for item in record.commitments
                ),
                goals=tuple(
                    Goal(
                        name=item.name,
                        target_amount=item.target_amount,
                        current_amount=item.current_amount,
                        monthly_contribution=item.monthly_contribution,
                        priority=item.priority,
                        deadline_month=item.deadline_month,
                    )
                    for item in record.goals
                ),
                current_savings=record.current_savings,
            )

    def list_profiles(self) -> tuple[ProfileSummary, ...]:
        with self.database.session() as session:
            records = session.scalars(
                select(ProfileRecord).order_by(ProfileRecord.id)
            ).all()
            return tuple(
                ProfileSummary(
                    id=item.id,
                    display_name=item.display_name,
                    persona_type=item.persona_type,
                    city_type=item.city_type,
                )
                for item in records
            )

    def get_history(self, profile_id: int) -> tuple[MonthlyHistoryEntry, ...] | None:
        with self.database.session() as session:
            if session.get(ProfileRecord, profile_id) is None:
                return None
            records = session.scalars(
                select(MonthlyHistoryRecord)
                .where(MonthlyHistoryRecord.profile_id == profile_id)
                .order_by(
                    MonthlyHistoryRecord.record_date,
                    MonthlyHistoryRecord.kind,
                    MonthlyHistoryRecord.category,
                )
            ).all()
            return tuple(
                MonthlyHistoryEntry(
                    record_date=item.record_date,
                    kind=HistoryKind(item.kind),
                    category=item.category,
                    amount=item.amount,
                )
                for item in records
            )

    def get_scenario(self, scenario_id: int) -> Scenario | None:
        with self.database.session() as session:
            record = session.get(ScenarioRecord, scenario_id)
            if record is None:
                return None
            return Scenario(
                scenario_type=ScenarioType(record.scenario_type),
                amount=record.amount,
                annual_rate_percent=record.annual_rate_percent,
                tenure_months=record.tenure_months,
                delay_months=record.delay_months,
                include_what_ifs=record.include_what_ifs,
            )

    def save_scenario(self, profile_id: int, scenario: Scenario) -> int:
        with self.database.session() as session:
            if session.get(ProfileRecord, profile_id) is None:
                raise LookupError(f"Profile {profile_id} does not exist")
            record = ScenarioRecord(
                profile_id=profile_id,
                scenario_type=scenario.scenario_type.value,
                amount=scenario.amount,
                annual_rate_percent=scenario.annual_rate_percent,
                tenure_months=scenario.tenure_months,
                delay_months=scenario.delay_months,
                include_what_ifs=scenario.include_what_ifs,
            )
            session.add(record)
            session.flush()
            return record.id

    def save_scenario_result(self, scenario_id: int, result: ScenarioResult) -> int:
        if not result.months:
            raise ValueError("Scenario result must contain at least one month")
        run = ScenarioRunRecord(
            scenario_id=scenario_id,
            variant=result.variant,
            horizon_months=len(result.months),
            first_negative_balance_month=result.first_negative_balance_month,
            minimum_balance=result.minimum_balance,
            total_interest_paid=result.total_interest_paid,
            goal_delays=[
                {
                    "goal_name": item.goal_name,
                    "planned_completion_month": item.planned_completion_month,
                    "actual_completion_month": item.actual_completion_month,
                    "delay_months": item.delay_months,
                }
                for item in result.goal_delays
            ],
            monthly_results=[
                MonthlyResultRecord(
                    month_index=item.month,
                    income=item.income,
                    living_expenses=item.living_expenses,
                    commitment_payments=item.commitment_payments,
                    decision_outflow=item.decision_outflow,
                    goal_contributions=item.goal_contributions,
                    closing_balance=item.closing_balance,
                    goal_progress=[
                        {"name": name, "amount": str(amount)}
                        for name, amount in item.goal_progress
                    ],
                )
                for item in result.months
            ],
        )
        with self.database.session() as session:
            if session.get(ScenarioRecord, scenario_id) is None:
                raise LookupError(f"Scenario {scenario_id} does not exist")
            session.add(run)
            session.flush()
            return run.id

    def get_scenario_result(self, run_id: int) -> ScenarioResult | None:
        with self.database.session() as session:
            run = session.scalar(
                select(ScenarioRunRecord)
                .where(ScenarioRunRecord.id == run_id)
                .options(selectinload(ScenarioRunRecord.monthly_results))
            )
            if run is None:
                return None
            goal_delays = tuple(
                GoalDelay(
                    goal_name=str(item["goal_name"]),
                    planned_completion_month=item["planned_completion_month"],
                    actual_completion_month=item["actual_completion_month"],
                    delay_months=item["delay_months"],
                )
                for item in run.goal_delays
            )
            monthly_results = tuple(
                MonthlyResult(
                    month=item.month_index,
                    income=item.income,
                    living_expenses=item.living_expenses,
                    commitment_payments=item.commitment_payments,
                    decision_outflow=item.decision_outflow,
                    goal_contributions=item.goal_contributions,
                    closing_balance=item.closing_balance,
                    goal_progress=tuple(
                        (str(goal["name"]), Decimal(str(goal["amount"])))
                        for goal in item.goal_progress
                    ),
                )
                for item in run.monthly_results
            )
            return ScenarioResult(
                variant=run.variant,
                months=monthly_results,
                first_negative_balance_month=run.first_negative_balance_month,
                minimum_balance=run.minimum_balance,
                total_interest_paid=run.total_interest_paid,
                goal_delays=goal_delays,
            )

    def list_scenario_runs(self, profile_id: int) -> tuple[ScenarioRunSummary, ...]:
        with self.database.session() as session:
            rows = session.execute(
                select(ScenarioRunRecord, ScenarioRecord)
                .join(ScenarioRecord)
                .where(ScenarioRecord.profile_id == profile_id)
                .order_by(ScenarioRunRecord.id.desc())
            ).all()
            return tuple(
                ScenarioRunSummary(
                    id=run.id,
                    scenario_id=scenario.id,
                    scenario_type=scenario.scenario_type,
                    amount=scenario.amount,
                    variant=run.variant,
                    horizon_months=run.horizon_months,
                    minimum_balance=run.minimum_balance,
                    first_negative_balance_month=run.first_negative_balance_month,
                    total_interest_paid=run.total_interest_paid,
                )
                for run, scenario in rows
            )
