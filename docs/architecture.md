# Architecture and data model

## Layers

```mermaid
flowchart TD
    UI[Streamlit pages] --> CORE[finwise.core<br/>Decimal domain models and calculations]
    UI --> DATA[finwise.data<br/>SQLAlchemy repository and synthetic generator]
    UI --> AI[finwise.ai<br/>explanation service and guardrails]
    DATA --> DB[(SQLite by default<br/>PostgreSQL via SQLAlchemy URL and driver)]
    AI --> CORE
    AI --> PROVIDER[TextProvider interface]
    PROVIDER --> CLAUDE[Optional Anthropic adapter]
```

- `finwise.core` contains typed profile/scenario models, EMI calculations,
  metrics, scoring, simulation, and neutral scenario-comparison summaries. It
  has no Streamlit or LLM dependencies.
- `finwise.data` maps persisted records to core types and seeds an empty local
  database with synthetic profiles.
- `finwise.app` collects inputs, invokes the core/repository, and renders
  tables, charts, disclaimers, and assumptions.
- `finwise.ai` constructs context JSON from profile facts and Python outputs,
  calls a provider, validates JSON and scope, and supplies fallback/refusal
  responses. The AI layer never computes financial outputs.

## Data model

```mermaid
erDiagram
    PROFILES ||--o{ INCOME_SOURCES : has
    PROFILES ||--o{ EXPENSES : has
    PROFILES ||--o{ COMMITMENTS : has
    PROFILES ||--o{ GOALS : tracks
    PROFILES ||--o{ MONTHLY_HISTORY : records
    PROFILES ||--o{ SCENARIOS : proposes
    SCENARIOS ||--o{ SCENARIO_RUNS : produces
    SCENARIO_RUNS ||--o{ MONTHLY_RESULTS : contains

    PROFILES {
        int id PK
        string display_name
        string persona_type
        string synthetic_gender
        string city_type
        string currency
        decimal current_savings
    }
    INCOME_SOURCES {
        int id PK
        int profile_id FK
        string name
        decimal monthly_amount
    }
    EXPENSES {
        int id PK
        int profile_id FK
        string category
        decimal monthly_amount
        bool is_fixed
        bool is_essential
    }
    COMMITMENTS {
        int id PK
        int profile_id FK
        string kind
        decimal monthly_amount
        int remaining_months
        decimal principal
        decimal annual_rate_percent
    }
    GOALS {
        int id PK
        int profile_id FK
        string name
        decimal target_amount
        decimal current_amount
        decimal monthly_contribution
    }
    MONTHLY_HISTORY {
        int id PK
        int profile_id FK
        date record_date
        string kind
        string category
        decimal amount
    }
    SCENARIOS {
        int id PK
        int profile_id FK
        string scenario_type
        decimal amount
        decimal annual_rate_percent
        int tenure_months
    }
    SCENARIO_RUNS {
        int id PK
        int scenario_id FK
        string variant
        int horizon_months
        decimal minimum_balance
        decimal total_interest_paid
    }
    MONTHLY_RESULTS {
        int id PK
        int run_id FK
        int month_index
        decimal closing_balance
        decimal goal_contributions
    }
```

## Calculation and persistence flow

1. The UI converts submitted values to typed core models; model constructors
   validate nonnegative amounts and scenario constraints.
2. The core uses `Decimal` to calculate dashboard metrics, amortization
   schedules, and per-month cash-flow results.
3. The repository persists scenario inputs, each variant, and monthly outputs.
4. An optional explanation request serializes profile metrics and precomputed
   outputs to JSON. Pydantic validates the response; numeric and tone/scope
   guardrails replace invalid responses with a static fallback.

## Database notes

`FINWISE_DATABASE_URL` overrides the default `sqlite:///finwise.db`. SQLite
foreign-key checks are enabled. SQLAlchemy abstracts the models and repository,
but a compatible PostgreSQL DBAPI package must be installed before using a
PostgreSQL URL. Schema creation currently uses `create_all`; there are no
versioned migrations or production database operations.
