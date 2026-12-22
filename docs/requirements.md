# Product requirements and assumptions

## Goal

Provide a financial-health and decision-support companion for students and
young professionals in India. The app helps users explore the cash-flow impact
of a proposed decision; it does not make the decision for them.

## Users and constraints

- Primary users: students, early-career professionals, and young professionals.
- Currency display and financial examples: Indian rupees (INR, ₹).
- All supplied and generated development data must be synthetic.
- The app is educational, not regulated financial advice. It must not recommend
  specific securities or financial products, promise returns, or give tax or
  legal advice.
- Every result page displays assumptions and a disclaimer. Users remain the
  final decision-makers.

## Functional requirements

1. **Financial profile**
   - Enter one or more income sources, expenses, subscriptions, existing EMIs,
     current liquid savings, and a savings goal.
   - Label expenses as fixed/variable and essential/discretionary where
     supported by the UI and domain model.
2. **Financial health**
   - Calculate savings rate, expense-to-income ratio, EMI-to-income ratio,
     emergency-fund coverage, and a transparent 0–100 heuristic score.
   - Flag EMI-to-income above 40%.
   - Show expense breakdown, 12-month baseline cash flow, and goal progress.
3. **Scenario simulation**
   - Simulate a 12–24 month horizon for a one-time purchase, new subscription,
     new EMI, income change, or variable-expense cut.
   - Show monthly projected balance, first negative-balance month, goal delay,
     and loan interest where applicable.
   - Purchase cases include baseline, upfront, installment, and delayed
     purchase. Other decision types include baseline, proposed, and delayed
     variants. Optional stress cases apply income −10% and expenses +10%.
4. **Scenario comparison**
   - Compare up to four saved variants in a table and chart.
   - Present trade-offs without ranking or recommending options.
5. **Financial-literacy explanation**
   - Give an optional plain-language explanation, risks, considerations, and
     glossary entries for EMI, emergency fund, and opportunity cost.
   - Answer in-scope financial-literacy questions using profile context.
   - Validate structured output and numeric grounding. Refuse out-of-scope
     requests and show a static fallback when the provider is unavailable.
6. **Persistence and synthetic data**
   - Persist profiles, monthly history, scenarios, runs, and monthly outputs
     using SQLAlchemy; SQLite is the local default.
   - Generate at least 30 reproducible synthetic personas with 12 months of
     income and expense history, including irregular-income and high-debt
     cases.
7. **Quality and evaluation**
   - Test deterministic formulas and edge cases, persistence, and AI guardrails.
   - Provide an offline rubric/bias-evaluation harness and an opt-in live mode.

## Calculation and AI boundary

Python `Decimal` calculations are the source of every financial number.
`finwise.ai.explainer` serializes profile facts and already-calculated results
as JSON. The language model is instructed not to calculate or alter figures;
Pydantic schema validation and tone/scope/numeric checks reject unacceptable
output. The application adds its own disclaimer.

## Current prototype scope and assumptions

- Streamlit is the interface; pandas and Plotly render tables and charts.
- SQLAlchemy is the persistence abstraction. SQLite is the local default.
- Claude is accessed through an optional provider adapter. Both
  `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL` must be configured.
- The built-in profile form creates one selected profile at a time and includes
  one primary goal; the core model can represent multiple incomes, expenses,
  commitments, and goals.
- Scenario projections keep unmodified monthly income/expenses constant and
  omit taxes, inflation, investment returns, and unentered costs.
- No production authentication, deployment hardening, or optional ML model is
  currently included.

## Acceptance checks

- A fresh local database starts with 36 synthetic profiles.
- Core calculations and validation are deterministic and tested without UI or
  LLM dependencies.
- Scenario outputs persist and can be compared.
- AI output cannot change numeric results; no-key/provider failures leave
  deterministic features available.
- The app visibly presents educational-only disclaimers and assumptions.
