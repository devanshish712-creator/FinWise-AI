# Step 2 — Architecture, contracts, and four-week plan

## Decisions and planning assumptions

| Topic | Proposed decision | Status |
|---|---|---|
| UI | Streamlit | Proposed default; already used by the prototype, but the choice placeholder was not selected. |
| LLM | Anthropic Claude behind `TextProvider` | Proposed default; already used by the prototype, but the provider placeholder was not selected. |
| Currency | INR (₹) | Confirmed. |
| ML stretch | Out of scope for the four-week MVP | Proposed to protect the calculation, testing, and user-feedback critical path; please confirm. |
| Team | Four people, anonymized as A–D | Planning assumption; actual headcount and names are unconfirmed. |
| Start | Monday, 23 Nov 2026; finish Sunday, 20 Dec 2026 | Proposed dates from the current date; replace if your start date differs. |
| Data | Fictional personas and synthetic values only | Product constraint. No real identity or account data is collected. |

This is a forward-looking team contract; it does not change application code.
Some layers and functionality already exist in the prototype. The SQLAlchemy
definitions below describe the target schema, including AI/evaluation records
that are not all represented in the current database.

## Deliverable 1 — System architecture

### Layered architecture

```mermaid
flowchart LR
    U[User]
    UI[Streamlit UI<br/>profile, dashboard, simulator, compare, learn]
    S[Application services<br/>validation, orchestration, presentation DTOs]
    C[finwise.core<br/>Decimal domain models, EMI, metrics, score, simulation]
    D[finwise.data<br/>repository, SQLAlchemy models, synthetic generator]
    A[finwise.ai<br/>context builder, prompts, output validation, guardrails]
    DB[(SQLite for local development<br/>PostgreSQL for hosted persistence)]
    P[TextProvider interface]
    LLM[Anthropic Claude API<br/>optional external service]

    U --> UI --> S
    S --> C
    S --> D
    S --> A
    D <--> DB
    A --> P --> LLM
    A --> C
```

- **UI:** captures synthetic profile/proposal inputs and renders calculated
  results, assumptions, and disclaimer. It contains no financial formulas.
- **Services:** validates requests, coordinates the core, repository, and
  optional explainer, and handles explicit failures.
- **`core/`:** owns typed domain inputs, money calculations, simulation, and
  health-score rules. **It must have no UI, database, network, or LLM imports.**
- **`data/`:** persistence/repository mappings and deterministic synthetic
  persona/history generation.
- **`ai/`:** serializes already-calculated facts, calls a provider, validates
  structured output, applies guardrails, and selects refusal/fallback responses.
- **External dependencies:** SQLAlchemy database and optional Anthropic API.
  The core must work when both are unavailable.

### Main data flow

```mermaid
sequenceDiagram
    actor User
    participant UI as Streamlit UI
    participant S as Application service
    participant Core as Python finance core
    participant DB as SQLAlchemy database
    participant AI as AI explainer and guardrails
    participant LLM as Optional Claude API

    User->>UI: Enter synthetic profile and proposed decision
    UI->>S: Validated profile and scenario contract
    S->>Core: Calculate metrics and simulate scenarios
    Core-->>S: Deterministic Decimal results
    S->>DB: Save profile/scenario/result projections
    DB-->>S: Saved identifiers
    S-->>UI: Results, visible assumptions, disclaimer
    opt User requests an explanation
        UI->>S: Explain saved/calculated results
        S->>AI: Profile facts + precomputed result JSON
        AI->>LLM: Structured context and versioned prompt
        LLM-->>AI: Candidate JSON
        AI->>AI: Parse schema, numeric grounding, tone/scope checks
        alt Valid response
            AI-->>S: Validated explanation + application disclaimer
        else Timeout, invalid JSON, or guardrail failure
            AI-->>S: Static fallback/refusal; calculation unchanged
        end
        S-->>UI: Explanation, assumptions, and disclaimer
    end
```

### UI choice (proposed)

Streamlit is the prototype default: it supports a fast, single-language Python
build, charts, and an interactive demo with little frontend overhead. This
fits a four-week student project. Its trade-offs are less control over complex
responsive UX, auth, and production-scale frontend behavior than a separate
FastAPI/frontend stack. Revisit only if the team needs those capabilities.

### AI failure behavior

| Failure | User-visible behavior | Data/math behavior |
|---|---|---|
| Timeout, rate limit, or provider/network error | Show concise “explanation unavailable” fallback and retry guidance; keep glossary and disclaimer. | Do not alter or discard saved calculations; report failure status without exposing secrets. |
| Invalid JSON/schema | Reject candidate and show fallback. | Do not parse partial prose or infer missing fields. |
| Unsupported number or unsafe/out-of-scope answer | Reject candidate; out-of-scope user requests get a fixed educational refusal. | Never substitute model-supplied values into results. |
| Missing credentials | Explain that AI is disabled; all deterministic pages remain usable. | No provider request. |

Persist only status/version and the validated explanation if retention is
approved. Do not retain raw prompts or candidate output by default.

## Deliverable 2 — Data model

### ERD

```mermaid
erDiagram
    PROFILE ||--o{ INCOME_SOURCE : has
    PROFILE ||--o{ EXPENSE : has
    PROFILE ||--o{ RECURRING_COMMITMENT : has
    PROFILE ||--o{ GOAL : tracks
    PROFILE ||--o{ SCENARIO : proposes
    SCENARIO ||--o{ SCENARIO_RESULT : produces
    SCENARIO_RESULT ||--|{ PROJECTION_MONTH : contains
    SCENARIO_RESULT ||--o{ AI_EXPLANATION : may_explain
    SCENARIO ||--o{ AI_EXPLANATION : may_explain
    PROFILE ||--o{ AI_EXPLANATION : asks
    PROFILE o|--o{ EVALUATION_LOG : synthetic_group
    SCENARIO_RESULT o|--o{ EVALUATION_LOG : evaluated_as

    PROFILE {
        bigint id PK
        string display_name
        string persona_type
        string synthetic_gender
        string city_type
        string currency
        numeric current_savings
    }
    INCOME_SOURCE {
        bigint id PK
        bigint profile_id FK
        string name
        numeric monthly_amount
    }
    EXPENSE {
        bigint id PK
        bigint profile_id FK
        string category
        numeric monthly_amount
        boolean is_fixed
        boolean is_essential
    }
    RECURRING_COMMITMENT {
        bigint id PK
        bigint profile_id FK
        string kind
        numeric monthly_amount
        integer remaining_months
        numeric principal
        numeric annual_rate_percent
    }
    GOAL {
        bigint id PK
        bigint profile_id FK
        string name
        numeric target_amount
        numeric current_amount
        numeric monthly_contribution
        integer priority
        integer deadline_month
    }
    SCENARIO {
        bigint id PK
        bigint profile_id FK
        string scenario_type
        numeric amount
        integer horizon_months
        json assumptions
        datetime created_at
    }
    SCENARIO_RESULT {
        bigint id PK
        bigint scenario_id FK
        string variant
        integer horizon_months
        integer first_negative_balance_month
        numeric minimum_balance
        numeric total_interest_paid
        json goal_delays
    }
    PROJECTION_MONTH {
        bigint id PK
        bigint result_id FK
        integer month_index
        numeric closing_balance
        numeric income
        numeric living_expenses
        numeric commitment_payments
        numeric decision_outflow
        numeric goal_contributions
    }
    AI_EXPLANATION {
        bigint id PK
        bigint profile_id FK
        bigint scenario_id FK
        bigint result_id FK
        string status
        string prompt_version
        string provider_model
        json validated_output
        datetime created_at
    }
    EVALUATION_LOG {
        bigint id PK
        bigint profile_id FK
        bigint result_id FK
        string mode
        string synthetic_group
        numeric accuracy_score
        numeric clarity_score
        numeric neutrality_score
        boolean guardrails_passed
        datetime created_at
    }
```

### Field dictionary

`Numeric(p,s)` means exact decimal storage. FKs cascade when a parent profile,
scenario, or result is deleted. `NULL` means unavailable/not applicable. Field
names marked **synthetic** must only contain fictional/demo values.

#### Profile

| Field | Type / constraints | Purpose |
|---|---|---|
| `id` | `BIGINT`, PK | Internal synthetic profile key. |
| `display_name` | `VARCHAR(80)`, required, **synthetic** | Fictional alias; never a legal name. |
| `persona_type` | `VARCHAR(24)`, required, **synthetic** | Student/fresher/professional cohort. |
| `synthetic_gender` | `VARCHAR(24)`, nullable, **synthetic** | Optional synthetic audit cohort only. |
| `city_type` | `VARCHAR(24)`, nullable, **synthetic** | Metro/tier city audit cohort; no address. |
| `currency` | `CHAR(3)`, default `INR`, check | Currency code; ₹ display. |
| `current_savings` | `NUMERIC(14,2)`, ≥ 0 | Synthetic liquid savings in rupees. |
| `created_at` | `TIMESTAMPTZ`, required | Record creation time; operational metadata. |

#### IncomeSource

| Field | Type / constraints | Purpose |
|---|---|---|
| `id` | `BIGINT`, PK | Income row identifier. |
| `profile_id` | `BIGINT`, FK, required, indexed | Owning synthetic profile. |
| `name` | `VARCHAR(80)`, required, **synthetic** | Label such as salary or stipend, not an employer. |
| `monthly_amount` | `NUMERIC(14,2)`, ≥ 0 | Synthetic monthly income in rupees. |

#### Expense

| Field | Type / constraints | Purpose |
|---|---|---|
| `id` | `BIGINT`, PK | Expense row identifier. |
| `profile_id` | `BIGINT`, FK, required, indexed | Owning synthetic profile. |
| `category` | `VARCHAR(60)`, required, **synthetic** | Fictional category, e.g. rent/food. |
| `monthly_amount` | `NUMERIC(14,2)`, ≥ 0 | Synthetic monthly expense in rupees. |
| `is_fixed` | `BOOLEAN`, required, default false | Distinguishes fixed and variable expenses. |
| `is_essential` | `BOOLEAN`, required, default true | Supports emergency-outflow metric. |

#### RecurringCommitment

| Field | Type / constraints | Purpose |
|---|---|---|
| `id` | `BIGINT`, PK | Commitment row identifier. |
| `profile_id` | `BIGINT`, FK, required, indexed | Owning synthetic profile. |
| `name` | `VARCHAR(80)`, required, **synthetic** | Fictional label; no provider/account number. |
| `kind` | `VARCHAR(16)`, enum `subscription`/`emi` | Commitment type. |
| `monthly_amount` | `NUMERIC(14,2)`, ≥ 0 | Monthly cash-flow payment in rupees. |
| `remaining_months` | `INTEGER`, nullable, ≥ 1 | Remaining duration if finite. |
| `principal` | `NUMERIC(14,2)`, nullable, ≥ 0 | EMI principal in rupees, when known. |
| `annual_rate_percent` | `NUMERIC(8,4)`, nullable, ≥ 0 | EMI annual rate as percent, when known. |

#### Goal

| Field | Type / constraints | Purpose |
|---|---|---|
| `id` | `BIGINT`, PK | Goal row identifier. |
| `profile_id` | `BIGINT`, FK, required, indexed | Owning synthetic profile. |
| `name` | `VARCHAR(80)`, required, **synthetic** | Fictional goal label. |
| `target_amount` | `NUMERIC(14,2)`, ≥ 0 | Target in rupees. |
| `current_amount` | `NUMERIC(14,2)`, 0…target | Synthetic progress in rupees. |
| `monthly_contribution` | `NUMERIC(14,2)`, ≥ 0 | Planned monthly contribution in rupees. |
| `priority` | `SMALLINT`, ≥ 1 | Stable ordering when cash is limited. |
| `deadline_month` | `INTEGER`, nullable, ≥ 1 | Optional relative deadline. |

#### Scenario

| Field | Type / constraints | Purpose |
|---|---|---|
| `id` | `BIGINT`, PK | Proposed-decision identifier. |
| `profile_id` | `BIGINT`, FK, required, indexed | Profile used for calculation. |
| `scenario_type` | `VARCHAR(32)`, enum | Purchase/subscription/EMI/income change/expense cut. |
| `amount` | `NUMERIC(14,2)`, required | Proposal amount in rupees; signed only for income change. |
| `annual_rate_percent` | `NUMERIC(8,4)`, nullable, ≥ 0 | Proposed installment annual rate. |
| `tenure_months` | `INTEGER`, nullable, 1…360 | Proposed installment tenure. |
| `delay_months` | `INTEGER`, default 3, 0…23 | Delay variant start. |
| `horizon_months` | `SMALLINT`, 12…24 | Projection horizon. |
| `include_what_ifs` | `BOOLEAN`, default false | Include −10% income/+10% expenses. |
| `created_at` | `TIMESTAMPTZ`, required | Scenario creation time. |

#### ScenarioResult

| Field | Type / constraints | Purpose |
|---|---|---|
| `id` | `BIGINT`, PK | One saved variant/run identifier. |
| `scenario_id` | `BIGINT`, FK, required, indexed | Parent proposal. |
| `variant` | `VARCHAR(32)`, required | Baseline/upfront/installment/delay/stress variant. |
| `horizon_months` | `SMALLINT`, 12…24 | Number of monthly projections. |
| `first_negative_balance_month` | `SMALLINT`, nullable | First month below zero, if any. |
| `minimum_balance` | `NUMERIC(14,2)` | Lowest projected closing balance in rupees. |
| `total_interest_paid` | `NUMERIC(14,2)`, ≥ 0 | Total proposed-loan interest in rupees. |
| `goal_delays` | `JSONB`, required | Per-goal baseline vs simulated timing summary. |
| `created_at` | `TIMESTAMPTZ`, required | Calculation save time. |

#### ProjectionMonth

| Field | Type / constraints | Purpose |
|---|---|---|
| `id` | `BIGINT`, PK | Monthly row identifier. |
| `result_id` | `BIGINT`, FK, required, indexed | Parent result variant. |
| `month_index` | `SMALLINT`, 1…24; unique with `result_id` | Relative month number. |
| `income` | `NUMERIC(14,2)` | Calculated monthly income in rupees. |
| `living_expenses` | `NUMERIC(14,2)` | Calculated monthly living expenses. |
| `commitment_payments` | `NUMERIC(14,2)` | Existing and scenario installment payments. |
| `decision_outflow` | `NUMERIC(14,2)` | One-time proposal outflow, if any. |
| `goal_contributions` | `NUMERIC(14,2)` | Contributions funded from available cash. |
| `closing_balance` | `NUMERIC(14,2)` | Monthly liquid balance in rupees. |

#### AIExplanation

| Field | Type / constraints | Purpose |
|---|---|---|
| `id` | `BIGINT`, PK | Explanation record identifier. |
| `profile_id` | `BIGINT`, FK, nullable | Synthetic profile context, when applicable. |
| `scenario_id` | `BIGINT`, FK, nullable | Proposal explained, when applicable. |
| `result_id` | `BIGINT`, FK, nullable | Result variant explained, when applicable. |
| `status` | `VARCHAR(16)`, enum | `ok`, `refused`, or `fallback`. |
| `prompt_version` | `VARCHAR(16)`, required | Reproducibility/audit label. |
| `provider_model` | `VARCHAR(100)`, nullable | Model identifier; never a credential. |
| `validated_output` | `JSONB`, nullable | Validated explanation only; omit raw prompts/candidates. |
| `created_at` | `TIMESTAMPTZ`, required | Explanation event time. |

#### EvaluationLog

| Field | Type / constraints | Purpose |
|---|---|---|
| `id` | `BIGINT`, PK | Evaluation row identifier. |
| `profile_id` | `BIGINT`, nullable FK | Synthetic persona only; nullable for fixture cases. |
| `result_id` | `BIGINT`, nullable FK | Evaluated synthetic result, if applicable. |
| `mode` | `VARCHAR(12)`, enum | `fixture` or opt-in `live`. |
| `synthetic_group` | `JSONB`, nullable | Synthetic subgroup labels only; no direct user attributes. |
| `accuracy_score` | `NUMERIC(4,3)`, 0…1 | Rubric accuracy score. |
| `clarity_score` | `NUMERIC(4,3)`, 0…1 | Rubric clarity score. |
| `neutrality_score` | `NUMERIC(4,3)`, 0…1 | Rubric neutrality score. |
| `guardrails_passed` | `BOOLEAN`, required | Aggregate pass/fail for guardrail checks. |
| `created_at` | `TIMESTAMPTZ`, required | Evaluation event time. |

### Money representation and synthetic-data policy

Use Python `Decimal` and SQL `NUMERIC(14,2)` for rupee amounts. This exactly
represents paise, avoids binary floating-point rounding in finance math, and
maps cleanly to PostgreSQL. Serialize decimal values in JSON as strings, not
JSON floating-point numbers. JSON columns use the SQLAlchemy `JSON` type for
SQLite/PostgreSQL portability. Rates use `NUMERIC(8,4)`; months and priorities
use integers.

Only generated personas, fictional aliases, fictional income/expense labels,
and synthetic histories are stored. No real name, email, phone, street
address, bank/account/card identifier, employer identity, or linked bank data
is collected. Gender/city columns, if retained, are explicitly synthetic
cohort labels and are used only for aggregate evaluation. This is a product
constraint, not a claim that the current prototype provides production privacy
or authentication. `Profile` is the user-facing root; there is no separate
identity/authentication `User` table because accounts and real user identity
are out of scope.

### SQLAlchemy model stubs (contract only; no implementation)

These are schema stubs for discussion; they do not modify or create app code.

```python
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger, Boolean, DateTime, ForeignKey, Integer, JSON, Numeric, String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ProfileRecord(Base):
    __tablename__ = "profiles"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    persona_type: Mapped[str] = mapped_column(String(24), nullable=False)
    synthetic_gender: Mapped[str | None] = mapped_column(String(24))
    city_type: Mapped[str | None] = mapped_column(String(24))
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    current_savings: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class IncomeSourceRecord(Base):
    __tablename__ = "income_sources"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    monthly_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)


class ExpenseRecord(Base):
    __tablename__ = "expenses"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id"), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    monthly_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    is_fixed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    is_essential: Mapped[bool] = mapped_column(Boolean, nullable=False)


class RecurringCommitmentRecord(Base):
    __tablename__ = "recurring_commitments"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    monthly_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    remaining_months: Mapped[int | None] = mapped_column(Integer)
    principal: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    annual_rate_percent: Mapped[Decimal | None] = mapped_column(Numeric(8, 4))


class GoalRecord(Base):
    __tablename__ = "goals"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    target_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    current_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    monthly_contribution: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    deadline_month: Mapped[int | None] = mapped_column(Integer)


class ScenarioRecord(Base):
    __tablename__ = "scenarios"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("profiles.id"), nullable=False)
    scenario_type: Mapped[str] = mapped_column(String(32), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    annual_rate_percent: Mapped[Decimal | None] = mapped_column(Numeric(8, 4))
    tenure_months: Mapped[int | None] = mapped_column(Integer)
    delay_months: Mapped[int] = mapped_column(Integer, nullable=False)
    horizon_months: Mapped[int] = mapped_column(Integer, nullable=False)
    include_what_ifs: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ScenarioResultRecord(Base):
    __tablename__ = "scenario_results"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("scenarios.id"), nullable=False)
    variant: Mapped[str] = mapped_column(String(32), nullable=False)
    horizon_months: Mapped[int] = mapped_column(Integer, nullable=False)
    first_negative_balance_month: Mapped[int | None] = mapped_column(Integer)
    minimum_balance: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_interest_paid: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    goal_delays: Mapped[list[dict[str, object]]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ProjectionMonthRecord(Base):
    __tablename__ = "projection_months"
    __table_args__ = (UniqueConstraint("result_id", "month_index"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    result_id: Mapped[int] = mapped_column(
        ForeignKey("scenario_results.id"), nullable=False
    )
    month_index: Mapped[int] = mapped_column(Integer, nullable=False)
    income: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    living_expenses: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    commitment_payments: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    decision_outflow: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    goal_contributions: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    closing_balance: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)


class AIExplanationRecord(Base):
    __tablename__ = "ai_explanations"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    profile_id: Mapped[int | None] = mapped_column(ForeignKey("profiles.id"))
    scenario_id: Mapped[int | None] = mapped_column(ForeignKey("scenarios.id"))
    result_id: Mapped[int | None] = mapped_column(ForeignKey("scenario_results.id"))
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(16), nullable=False)
    provider_model: Mapped[str | None] = mapped_column(String(100))
    validated_output: Mapped[dict[str, object] | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class EvaluationLogRecord(Base):
    __tablename__ = "evaluation_logs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    profile_id: Mapped[int | None] = mapped_column(ForeignKey("profiles.id"))
    result_id: Mapped[int | None] = mapped_column(ForeignKey("scenario_results.id"))
    mode: Mapped[str] = mapped_column(String(12), nullable=False)
    synthetic_group: Mapped[dict[str, str] | None] = mapped_column(JSON)
    accuracy_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    clarity_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    neutrality_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    guardrails_passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
```

## Deliverable 3 — Interface contracts

### Core signatures (typed stubs, no implementation)

```python
from collections.abc import Sequence
from decimal import Decimal

def calculate_metrics(profile: FinancialProfile) -> FinancialMetrics: ...

def calculate_emi(
    principal: Decimal,
    annual_rate_percent: Decimal,
    tenure_months: int,
) -> Decimal: ...

def simulate_scenario(
    profile: FinancialProfile,
    scenario: ScenarioInput,
    horizon_months: int,
) -> tuple[ScenarioResult, ...]: ...

def compare_scenarios(
    results: Sequence[ScenarioResult],
) -> ScenarioComparison: ...

def compute_health_score(metrics: FinancialMetrics) -> HealthScoreBreakdown: ...
```

`Decimal` is required at the finance boundary. UI formatting must not feed
rounded display strings back into the engine.

### Scenario input JSON contract and worked example

Money fields are decimal strings in INR. `amount_inr` is positive except for
`income_change`, where a negative value means reduced monthly income. Fields not
applicable to a scenario type are `null`; horizon is 12–24 months.

```json
{
  "schema_version": "1.0",
  "profile": {
    "monthly_income_inr": "50000.00",
    "expenses": [
      {"category": "rent", "monthly_amount_inr": "12000.00", "fixed": true, "essential": true},
      {"category": "food", "monthly_amount_inr": "8000.00", "fixed": false, "essential": true},
      {"category": "transport", "monthly_amount_inr": "3000.00", "fixed": false, "essential": true},
      {"category": "utilities", "monthly_amount_inr": "2000.00", "fixed": true, "essential": true},
      {"category": "personal", "monthly_amount_inr": "2000.00", "fixed": false, "essential": false}
    ],
    "commitments": [
      {"kind": "emi", "monthly_amount_inr": "5000.00", "remaining_months": 12},
      {"kind": "subscription", "monthly_amount_inr": "600.00", "remaining_months": null}
    ],
    "current_savings_inr": "90000.00",
    "goals": [
      {
        "name": "Emergency buffer",
        "target_inr": "150000.00",
        "current_inr": "90000.00",
        "monthly_contribution_inr": "5000.00",
        "priority": 1,
        "deadline_month": 12
      }
    ]
  },
  "proposal": {
    "scenario_type": "one_time_purchase",
    "amount_inr": "20000.00",
    "annual_rate_percent": "12.0000",
    "tenure_months": 12,
    "delay_months": 3,
    "horizon_months": 12,
    "include_what_ifs": false
  }
}
```

Allowed `scenario_type` values: `one_time_purchase`, `new_subscription`,
`new_emi`, `income_change`, `expense_cut`. The above is a fictional example,
not financial guidance.

### Results JSON contract and worked example (AI input)

The service saves the deterministic result before any AI call. Every result
variant contains exactly `horizon_months` monthly balance records. Money is
serialized as strings; unavailable month/goal values are JSON `null`.

```json
{
  "schema_version": "1.0",
  "currency": "INR",
  "proposal": {
    "scenario_type": "one_time_purchase",
    "amount_inr": "20000.00",
    "annual_rate_percent": "12.0000",
    "tenure_months": 12,
    "delay_months": 3,
    "horizon_months": 12
  },
  "assumptions": [
    "Monthly income and expenses stay constant unless changed by a scenario.",
    "Taxes, inflation, investment returns, and unentered costs are excluded.",
    "Projections are deterministic estimates from the inputs, not predictions."
  ],
  "results": [
    {
      "variant": "baseline",
      "first_negative_balance_month": null,
      "minimum_balance_inr": "102400.00",
      "total_interest_paid_inr": "0.00",
      "goal_delays": [{"goal_name": "Emergency buffer", "delay_months": 0}],
      "monthly_projection": [
        {"month": 1, "closing_balance_inr": "102400.00"},
        {"month": 2, "closing_balance_inr": "114800.00"},
        {"month": 3, "closing_balance_inr": "127200.00"},
        {"month": 4, "closing_balance_inr": "139600.00"},
        {"month": 5, "closing_balance_inr": "152000.00"},
        {"month": 6, "closing_balance_inr": "164400.00"},
        {"month": 7, "closing_balance_inr": "176800.00"},
        {"month": 8, "closing_balance_inr": "189200.00"},
        {"month": 9, "closing_balance_inr": "201600.00"},
        {"month": 10, "closing_balance_inr": "214000.00"},
        {"month": 11, "closing_balance_inr": "226400.00"},
        {"month": 12, "closing_balance_inr": "238800.00"}
      ]
    },
    {
      "variant": "pay_upfront",
      "first_negative_balance_month": null,
      "minimum_balance_inr": "82400.00",
      "total_interest_paid_inr": "0.00",
      "goal_delays": [{"goal_name": "Emergency buffer", "delay_months": 0}],
      "monthly_projection": [
        {"month": 1, "closing_balance_inr": "82400.00"},
        {"month": 2, "closing_balance_inr": "94800.00"},
        {"month": 3, "closing_balance_inr": "107200.00"},
        {"month": 4, "closing_balance_inr": "119600.00"},
        {"month": 5, "closing_balance_inr": "132000.00"},
        {"month": 6, "closing_balance_inr": "144400.00"},
        {"month": 7, "closing_balance_inr": "156800.00"},
        {"month": 8, "closing_balance_inr": "169200.00"},
        {"month": 9, "closing_balance_inr": "181600.00"},
        {"month": 10, "closing_balance_inr": "194000.00"},
        {"month": 11, "closing_balance_inr": "206400.00"},
        {"month": 12, "closing_balance_inr": "218800.00"}
      ]
    },
    {
      "variant": "installment",
      "first_negative_balance_month": null,
      "minimum_balance_inr": "100623.02",
      "total_interest_paid_inr": "1323.70",
      "goal_delays": [{"goal_name": "Emergency buffer", "delay_months": 0}],
      "monthly_projection": [
        {"month": 1, "closing_balance_inr": "100623.02"},
        {"month": 2, "closing_balance_inr": "111246.04"},
        {"month": 3, "closing_balance_inr": "121869.06"},
        {"month": 4, "closing_balance_inr": "132492.08"},
        {"month": 5, "closing_balance_inr": "143115.10"},
        {"month": 6, "closing_balance_inr": "153738.12"},
        {"month": 7, "closing_balance_inr": "164361.14"},
        {"month": 8, "closing_balance_inr": "174984.16"},
        {"month": 9, "closing_balance_inr": "185607.18"},
        {"month": 10, "closing_balance_inr": "196230.20"},
        {"month": 11, "closing_balance_inr": "206853.22"},
        {"month": 12, "closing_balance_inr": "217476.30"}
      ]
    },
    {
      "variant": "delay_purchase",
      "first_negative_balance_month": null,
      "minimum_balance_inr": "102400.00",
      "total_interest_paid_inr": "0.00",
      "goal_delays": [{"goal_name": "Emergency buffer", "delay_months": 0}],
      "monthly_projection": [
        {"month": 1, "closing_balance_inr": "102400.00"},
        {"month": 2, "closing_balance_inr": "114800.00"},
        {"month": 3, "closing_balance_inr": "127200.00"},
        {"month": 4, "closing_balance_inr": "119600.00"},
        {"month": 5, "closing_balance_inr": "132000.00"},
        {"month": 6, "closing_balance_inr": "144400.00"},
        {"month": 7, "closing_balance_inr": "156800.00"},
        {"month": 8, "closing_balance_inr": "169200.00"},
        {"month": 9, "closing_balance_inr": "181600.00"},
        {"month": 10, "closing_balance_inr": "194000.00"},
        {"month": 11, "closing_balance_inr": "206400.00"},
        {"month": 12, "closing_balance_inr": "218800.00"}
      ]
    }
  ]
}
```

This example was checked against the current deterministic Python engine. It
assumes a ₹50,000 salary, ₹27,000 living expenses, ₹5,600 existing commitments,
₹90,000 current savings, and the goal shown above. Goal tracking is separate
from liquid cash; the same earmarked savings must not be added to liquid
savings a second time.

### AI explanation output schema and worked example

Pydantic-equivalent contract: `summary: str`, `risks: list[str]`,
`considerations: list[str]`, `glossary: list[{term: str, explanation: str}]`,
`disclaimer: str`. Require the glossary terms EMI, emergency fund, and
opportunity cost. The application supplies/overwrites the disclaimer.

```json
{
  "summary": "The installment variant spreads the purchase cost across the projection, while the upfront variant lowers the first projected balance. The calculated results do not account for unentered costs.",
  "risks": [
    "A projected balance is sensitive to the income, expense, and commitment amounts entered."
  ],
  "considerations": [
    "Would comparing the monthly payment schedule with the assumptions help clarify the trade-offs?"
  ],
  "glossary": [
    {"term": "EMI", "explanation": "A periodic loan payment that includes principal and interest."},
    {"term": "Emergency fund", "explanation": "Accessible savings set aside for unexpected expenses."},
    {"term": "Opportunity cost", "explanation": "The value of the next-best use of money or time."}
  ],
  "disclaimer": "Educational information only; not financial, investment, tax, or legal advice. You make the final decision."
}
```

### LLM provider interface (stub)

```python
from typing import Protocol

class TextProvider(Protocol):
    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        timeout_seconds: float,
    ) -> str: ...
```

Provider adapters must not calculate finance figures. Configuration/secrets
come from environment or a secret manager, never source control.

## Deliverable 4 — Four-week project plan

### Gantt

Dates below are tentative and assume a 23 Nov 2026 start. `[CP]` marks critical
path tasks; parallel work is shown on separate rows.

```mermaid
gantt
    title FinWise AI — proposed four-week schedule
    dateFormat YYYY-MM-DD
    axisFormat %b %d
    section Week 1 — requirements and design
    [CP] Confirm requirements, contracts, and architecture :crit, w1design, 2026-11-23, 3d
    User interviews and baseline journey research :research1, 2026-11-23, 3d
    Repo workflow, CI skeleton, and synthetic-data rules :repo, 2026-11-24, 3d
    Core engine skeleton and calculation test plan :crit, corestart, after w1design, 2d
    section Week 2 — core/data/UI vertical slice
    [CP] Core metrics, EMI, and one simulation path :crit, core, 2026-11-30, 4d
    SQLAlchemy schema and synthetic personas :data, 2026-11-30, 4d
    UI profile and dashboard foundation :ui, 2026-11-30, 4d
    [CP] Vertical slice integration and checkpoint :crit, slice, 2026-12-04, 1d
    User feedback on profile/dashboard slice :feedback2, 2026-12-03, 2d
    section Week 3 — scenarios and AI
    [CP] Scenario variants and result persistence :crit, variants, 2026-12-07, 3d
    Scenario comparison page :compare, 2026-12-07, 3d
    Provider interface, prompt, schema, guardrails :ai, 2026-12-07, 4d
    [CP] AI integration and end-to-end hardening :crit, e2e, after variants, 2d
    Mid-project usability sessions and feedback :feedback3, 2026-12-09, 2d
    section Week 4 — validation and delivery
    [CP] Calculation/edge-case regression and fixes :crit, regression, 2026-12-14, 3d
    AI evaluation and synthetic cohort audit :evaluation, 2026-12-14, 3d
    Deployment rehearsal and failure smoke tests :deploy, 2026-12-14, 3d
    Final user feedback and prioritized summary :feedback4, 2026-12-16, 2d
    [CP] Docs, demo rehearsal, and release review :crit, release, after regression, 2d
```

### Weekly exit criteria

| Week | Goal and work | Measurable exit criterion |
|---|---|---|
| **1 — Nov 23–29** | Confirm contracts/assumptions; interview 3–5 target users; create repo/CI conventions; begin tested core skeleton. | Approved decisions/contracts; 3 interview notes with no personal data; CI runs Ruff and pytest; representative EMI test passes. |
| **2 — Nov 30–Dec 6** | Complete core baseline metrics/EMI; persist profile/scenario/result; build profile/dashboard foundation; test with users. | **Mid-point vertical slice by Dec 4:** synthetic profile → one scenario → deterministic result visible and saved. ≥ 1 user feedback session; schema/core tests pass. |
| **3 — Dec 7–13** | Add all scenario variants/comparison; integrate optional AI, JSON validation and guardrails; run usability sessions. | Purchase variants and one non-purchase decision type pass; compare up to four saved variants; AI failure paths tested; ≥ 3 additional users provide feedback. |
| **4 — Dec 14–20** | Regression/edge cases; 20+ AI fixture scenarios, cohort audit; deployment rehearsal; final user feedback, docs and demo. | Full tests and CI green; ≥ 20 evaluation cases; documented synthetic-group audit; clean deployment smoke test or blocker recorded; final feedback summary and 5-minute demo rehearsed. |

### Critical path and parallel work

- **Critical path:** contracts → core calculations → Week 2 vertical slice →
  scenario variants/persistence → end-to-end integration → regression → release.
- **Parallel:** data schema/generator and UI foundation can start against the
  approved contract while core work proceeds; comparison and AI prompt work can
  proceed in Week 3 against frozen result/JSON schemas; evaluation and deployment
  rehearsals run alongside Week 4 regression.
- Hold a short daily sync; freeze cross-layer field names at the end of Week 1.
  Changes after freeze require a contract update and coordinated PRs.
- Research is scheduled in Weeks 1, 2, 3, and 4—not only at project end.

## Deliverable 5 — Team ownership and workflow

### Roles (four-person assumption)

| Person | Primary ownership | Additional ownership |
|---|---|---|
| **A** | Finance engine and financial-domain contracts | Calculation-test review |
| **B** | SQLAlchemy data layer and synthetic personas | Persistence/fixture-test review |
| **C** | Streamlit profile, dashboard, simulator, comparison UI | Usability research coordination |
| **D** | AI provider/prompts/guardrails | Evaluation, deployment, release checklist |

### RACI-style ownership

“Responsible” implements/leads the task; “Reviewer” is a different team member
and checks correctness before merge.

| Task | Responsible | Reviewer |
|---|---|---|
| Product contracts, core models, metrics, EMI, simulation | A | D |
| SQLAlchemy schema, repository, synthetic data | B | A |
| Profile/dashboard/simulator/comparison UI | C | A |
| Provider abstraction, prompts, AI output validation, guardrails | D | A |
| Cross-layer vertical-slice integration | C | B |
| Calculation and persistence regression suite | A (calculation), B (data) | D |
| AI evaluation, bias audit, safety report | D | B |
| Deployment smoke test and demo rehearsal | D | C |
| User research synthesis and feedback summary | C | D |

### Dependencies between members

| Handoff | Deliverable and due date |
|---|---|
| A → B, C, D | Frozen domain types, units, rounding and scenario/result contracts by **Nov 26**. |
| B → C, D | Repository API, schema, seeded synthetic profile fixtures by **Dec 2**. |
| A → C | Tested metrics and baseline simulator API by **Dec 2**; enables Dec 4 vertical slice. |
| A + B → C | Stable result schema and saved-run retrieval by **Dec 9**; enables comparison. |
| A + C → D | Precomputed results DTO and assumptions/disclaimer hook by **Dec 9**; enables grounded explanations. |
| D → team | Guardrail/evaluation interface and test fixtures by **Dec 11**. |
| All → D | Feature freeze and release candidates by **Dec 17**; final demo/review by **Dec 20**. |

### Git and AI-assisted development rules

- Branches: `feat/<short-name>`, `fix/<short-name>`, `docs/<short-name>`,
  `test/<short-name>`.
- Each PR needs one approval from a different team member; no self-approval.
- Commits: Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`).
- CI on every PR: `ruff check .` and `pytest`; include focused tests for behavior
  changes. Add Black check to CI if the team agrees in Week 1.
- Keep core changes independent of Streamlit, database, and LLM packages.
- Every AI-generated change must be read, tested, and understood by the person
  committing it. Note AI assistance in the PR description and identify the
  validation performed.

## Deliverable 6 — Risks and Definition of Done

### Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| LLM invents/changes a number | Medium | High | Only send calculated JSON; require structured schema; numeric grounding and scope/tone checks; static fallback; manual sample review. |
| API cost, latency, or rate limits | Medium | Medium | AI optional/offline by default; timeout and token limits; fixture evaluator; no automatic retries; disclose external data transfer. |
| ML stretch expands scope | Medium | High | Treat ML as out of scope unless approved and all core exit criteria pass; isolate stretch in a separately approved branch. |
| Calculation/rounding error | Medium | High | Decimal at boundaries; known-value and edge-case tests; independent reviewer; do not let charts or LLM perform arithmetic. |
| Merge conflicts/contracts drift | Medium | Medium | Freeze contracts Week 1; small PRs; cross-layer sync; different-member review; coordinate schema changes. |
| Member unavailable | Medium | High | Shared docs/tests; pair on critical interfaces; each owner names a backup reviewer; protect critical path over stretch work. |
| Deployment failure | Medium | Medium | Week 4 rehearsal, health check, offline mode, database backup/persistence plan; record blocked infrastructure explicitly. |
| Synthetic data mistaken for real or real PII entered | Low | High | Synthetic-only notices, fictional personas, no auth/bank integrations, no PII fields, sanitize evaluation logs. |

### Definition of Done (per feature)

- [ ] Code follows the agreed layer boundary; core has no UI, database, or LLM dependency.
- [ ] Tests cover the happy path, invalid input, and relevant edge cases; CI passes.
- [ ] Public contract and directly related documentation are updated.
- [ ] A different team member reviewed and approved the PR.
- [ ] Author understands/tests all AI-generated changes and records this in PR notes.
- [ ] UI result shows assumptions and educational-use disclaimer where applicable.
- [ ] Feature is demonstrated on synthetic data and manual verification is recorded.

### Explicitly out of scope (proposed MVP)

- Real user financial, identity, bank, or payment data; account aggregation/open
  banking; authentication or multi-tenant privacy/security guarantees.
- Specific investment/insurance/product recommendations, trading, guaranteed
  returns, tax/legal advice, or decisions made on the user’s behalf.
- Production-grade model-risk certification or claims that an LLM is unbiased.
- ML forecasting/anomaly detection unless separately approved after the core
  MVP, tests, research, and evaluation exit criteria are met.
- Complex tax, inflation, investment-return, credit-score, or macroeconomic
  forecasting; unsupported costs are explicitly excluded.
- Production SLA, compliance certification, and multi-region infrastructure.

## What to verify before approval

1. Confirm or change the proposed **Streamlit** UI and **Anthropic Claude**
   provider.
2. Confirm **four or five members**, names/roles, and the proposed **23 Nov 2026**
   start date.
3. Confirm whether ML is out of scope for the four-week MVP.
4. Review the money representation, scenario/result fields, and the worked
   example figures before treating these as frozen team contracts.
5. Confirm whether AI explanations should be persisted at all; the proposed
   privacy-minimizing default is to store only validated output/status/version
   for synthetic data, not prompts or raw candidates.

## Step 3 approval

Proposed exact name: **Build the Core Finance Engine and Unit Tests**.
Implementation starts only after approval of this Step 2 plan and contracts.
