# FinWise AI

## Live Website

https://finwise-ai-hzyz.onrender.com

FinWise AI is an INR-first financial health and decision-support prototype for
students and young professionals in India. It uses fictional, synthetic
financial data. Deterministic Python calculations produce every financial
figure; an optional Claude integration can explain those precomputed results
but cannot alter them. Users remain the decision-makers.

> **Educational use only.** This prototype is not financial, investment, tax,
> or legal advice. Do not enter real personal or financial information.

## Features

- Create financial profiles with income, categorized expenses, recurring
  subscriptions and EMIs, liquid savings, and a savings goal.
- Review savings rate, expense-to-income and EMI-to-income ratios, emergency
  fund coverage, a transparent 0–100 heuristic score, and cash-flow charts.
- Simulate purchases, new subscriptions, new EMIs, income changes, and expense
  cuts over 12–24 months. Purchase simulations include baseline, upfront,
  installment, and delay variants; optional stress cases reduce income by 10%
  or increase expenses by 10%.
- Compare up to four saved scenario variants, including minimum balance,
  negative-balance month, loan interest, and goal delays.
- Ask financial-literacy questions or request an explanation of calculated
  scenarios. Missing credentials and provider errors use a deterministic
  fallback.
- Seed an empty local database with 36 reproducible synthetic personas,
  including student, fresher, and professional profiles.

The optional machine-learning stretch feature is not included. NumPy is not a
direct dependency.

## How the project works

This project does **not** use a trained ML model to score or predict finances.
Python `Decimal` formulas calculate the financial metrics, EMI schedules, and
cash-flow simulations. The optional Claude language model only explains those
precomputed results; the default fake-provider mode makes no external API
request. The app uses Streamlit rather than exposing a separate public REST
API. Live Claude explanations use Anthropic's Messages API.

```mermaid
flowchart LR
    USER[User] --> UI[Streamlit pages]
    UI --> CORE[Python financial calculations]
    CORE --> RESULTS[Metrics and scenario results]
    RESULTS --> UI
    UI <--> DATA[SQLAlchemy repository]
    DATA <--> DB[(SQLite by default)]
    RESULTS -. Optional explanation .-> AI[Fake provider or Claude]
    AI --> CHECK[Validate response]
    CHECK --> UI
```

For the full technology stack, algorithm details, API boundaries, user journey,
and data model, see [the architecture guide](docs/architecture.md).

## Requirements and setup

Python 3.11 or newer is required. From PowerShell in the project directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

Run the app in the default no-cost fake-LLM mode:

```powershell
python -m streamlit run finwise/app/main.py
```

Streamlit creates `finwise.db` in the current working directory by default and
seeds it with synthetic data if it contains no profiles. Set
`FINWISE_DATABASE_URL` to a SQLAlchemy database URL to select another database.
The Docker image installs the Psycopg 3 driver for PostgreSQL; local
PostgreSQL use requires installing `requirements-prod.txt`.

## Docker

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Open `http://localhost:8501`. Compose persists the synthetic SQLite database
in a named volume. See [docs/deployment.md](docs/deployment.md) for hosting,
secrets, rollback, and smoke-test guidance.

### Optional Claude explanations

`USE_FAKE_LLM=true` is the default and uses a local, no-cost explanatory
provider. To opt in to Claude, set `USE_FAKE_LLM=false` and configure
`ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, plus the exact model's input/output
prices per million tokens. Live calls have a timeout, request-rate and daily
request limits, a 1,200-token output maximum, and a process-local daily spend
cap. Timeout/provider failures, exhausted limits, invalid JSON, and guardrail
failures use a deterministic fallback. For example, in PowerShell:

```powershell
$env:USE_FAKE_LLM = "false"
$env:ANTHROPIC_API_KEY = "<your-key>"
$env:ANTHROPIC_MODEL = "<supported-model-id>"
$env:FINWISE_LLM_INPUT_USD_PER_MILLION_TOKENS = "<model-input-price>"
$env:FINWISE_LLM_OUTPUT_USD_PER_MILLION_TOKENS = "<model-output-price>"
python -m streamlit run finwise/app/main.py
```

Never commit credentials. When Claude is enabled, the selected profile figures
and question are sent to Anthropic; use synthetic/demo data only. The in-app
spend counter resets on restart and is not shared across replicas. Keep fake
mode enabled on public demos and set a provider-side spending limit before
enabling live calls.

## Tests and evaluation

```powershell
python -m pytest -q
python -m scripts.evaluate_ai
```

The evaluator defaults to a deterministic fixture provider and makes no network
calls. To opt in to live evaluation, set both Claude environment variables and
run:

```powershell
python -m scripts.evaluate_ai --live --cases 24
```

Live evaluation invokes the configured model and may incur API charges. The
offline fixture results validate the evaluation harness, not live model
quality.

After deployment, the optional browser smoke test checks the health endpoint
and all five pages:

```powershell
python -m pip install playwright
python -m playwright install chromium
python -m scripts.smoke_test https://YOUR-SERVICE-URL
```

Style checks:

```powershell
python -m ruff check .
python -m black --check .
```

## Project layout

```text
finwise/
  ai/       Provider abstraction, prompts, validation, and explanation service
  app/      Streamlit entry point and Profile, Dashboard, Simulator, Compare,
            and Learn pages
  core/     UI- and LLM-independent typed financial models and calculations
  data/     SQLAlchemy persistence, history, and synthetic persona generator
tests/      Core, data, and AI tests
scripts/    Offline/live AI and synthetic-persona evaluation
docs/       Requirements, journeys, architecture, and evaluation report
```

See [docs/requirements.md](docs/requirements.md),
[docs/user-journeys.md](docs/user-journeys.md),
[docs/architecture.md](docs/architecture.md),
[Step 2 architecture and project plan](docs/step-2-architecture-and-plan.md),
[docs/evaluation-report.md](docs/evaluation-report.md), and the
[user-feedback template](docs/user-feedback-template.md),
[deployment guide](docs/deployment.md), and
[five-minute demo script](docs/demo_script.md).

## Important assumptions and limitations

- `Decimal`-based Python functions are authoritative for financial arithmetic.
  Charts convert values for display only.
- Projections hold monthly income and expenses constant unless the scenario
  changes them. Taxes, inflation, investment returns, and unentered costs are
  excluded; projections are not predictions.
- The health score is a transparent educational heuristic, not a financial
  rating or recommendation.
- The profile form creates profiles; it does not yet provide profile editing
  or deletion.
- Scenario and result records are persisted locally. This prototype does not
  implement authentication, authorization, production privacy controls, or
  host-specific deployment provisioning.
- Live Anthropic quality has not been evaluated. Do not interpret fixture-mode
  scores as evidence of live-model accuracy, fairness, or safety.

## Development workflow

Use feature branches, small reviewed changes, and the tests/style checks above.
Do not use real customer data for development or evaluation. Docker deployment
guidance and the five-minute demo walkthrough are in the `docs/` folder.
#