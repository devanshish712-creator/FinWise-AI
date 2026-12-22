# Five-minute FinWise AI demo

## Presenters and setup

Use the four team role labels from the project plan; replace them with team
members' names before presenting:

- **Presenter A — Product and safety**
- **Presenter B — Profile and dashboard**
- **Presenter C — Simulator and comparison**
- **Presenter D — AI guardrails and evaluation**

Use **Synthetic 003 - Professional** (or another generated professional
profile). Start with `USE_FAKE_LLM=true`, select the persona in the sidebar,
and verify the database contains synthetic data only. Keep the application
disclaimer visible. Do not use a real API key for the demo.

## Timed walkthrough

### 0:00–0:35 — Problem, product boundary (Presenter A)

**Click:** Open Profile; point to the synthetic-data notice.

**Say:** “Students and early-career professionals often need to compare a
purchase against recurring costs and savings goals. FinWise AI is an
educational decision-support prototype. Python calculates every number; the
user makes the final decision. It is not financial advice.”

### 0:35–1:20 — Profile and dashboard (Presenter B)

**Click:** Choose the synthetic professional persona, then open Dashboard.

**Say:** “This synthetic profile combines income, expenses, commitments,
savings, and a goal. The dashboard shows cash-flow metrics and a transparent
health-score breakdown. The assumptions and disclaimer stay visible; charts
are projections, not predictions.”

Point out savings rate, EMI-to-income note, emergency-fund coverage, expense
breakdown, projected cash flow, and goal progress. Do not claim a score is a
recommendation.

### 1:20–2:55 — ₹60,000 laptop decision (Presenter C)

**Click:** Open Simulator, select **One-time purchase**, enter **₹60,000**,
keep the displayed annual rate and tenure, and click **Simulate**. Show the
baseline, pay-upfront, installment, and delay variants.

**Say:** “The same proposal is evaluated under different timing/payment
assumptions. The table shows minimum balance, whether and when a balance goes
negative, total interest, and goal delay. These are scenario outputs, not a
ranking or instruction.”

Use the simulator's saved results to point out how upfront, EMI, and delay
affect the monthly balance chart. Read the actual figures shown on screen;
they depend on the selected synthetic persona and settings.

### 2:55–3:35 — Neutral comparison (Presenter C)

**Click:** Open Compare and select the saved laptop variants.

**Say:** “This side-by-side view highlights differences against the baseline.
It does not label an option best or worst; the user decides which trade-offs
matter.”

### 3:35–4:20 — AI explanation and guardrails (Presenter D)

**Click:** Return to Simulator and click **Explain calculated results**, then
open Learn and ask, “What does an emergency fund mean?”

**Say:** “The default demo uses a local FakeProvider, so no external model call
or API cost occurs. With live mode explicitly enabled, the model receives
precomputed JSON; it cannot change the math. The output is schema-validated,
checked for unsupported numbers and advice language, and always gets the
application disclaimer. Timeouts, invalid output, and usage caps show a
template fallback.”

### 4:20–5:00 — Evaluation, bias limits, close (Presenter D)

**Click:** Show the evaluation report.

**Say:** “The offline fixture harness passed 24 of 24 cases, with rubric means
of 1.00 and observed subgroup score spread of 0.00. This checks the harness
and a fixed fixture, not the live model. No live evaluation has been run, so
we do not claim live accuracy or fairness.”

Close with the synthetic-only boundary, then invite questions and feedback.

## Backup plan

1. **Live site unavailable:** run the local Compose demo with
   `USE_FAKE_LLM=true`; the deterministic simulator and local explanation
   remain available.
2. **Internet unavailable:** use a pre-recorded screen video and screenshots
   of Profile, Dashboard, laptop scenarios, Compare, Learn, and the evaluation
   report. Label them as recorded synthetic data and do not imply the live
   service is currently available.
3. **Provider unavailable or capped:** leave fake mode on; deterministic
   calculations remain the source of every result.
4. Rehearse locally before the session and verify the database is synthetic.

## Likely evaluator questions

1. **How do you prevent hallucinated numbers?**  
   The model receives structured calculated results; output is schema-checked
   and numeric values are compared with the input context. Invalid output is
   replaced by a static fallback.
2. **Why not let the AI calculate?**  
   Deterministic Python code is testable and authoritative. Generative text is
   used only to explain results and concepts.
3. **How are calculations validated?**  
   Unit and edge-case tests cover formulas, invalid input, zero income,
   negative balances, and scenario behavior; the synthetic profiles are also
   swept through scenarios.
4. **What does the bias result prove?**  
   Only that a fixed fixture scores evenly in the small offline harness. It
   does not establish that a live model is unbiased.
5. **What data is stored?**  
   Synthetic profiles, scenarios, and calculated results. Do not enter real
   personal or financial data; the prototype has no authentication.
6. **Does the model receive profile data?**  
   Fake mode sends nothing externally. In live mode, the selected synthetic
   profile context and question are sent to Anthropic.
7. **How do you limit API costs?**  
   Live calls require explicit opt-in, are capped by request rate, daily count,
   prompt/output token bounds, and a process-local estimated daily spend cap.
   The public demo should remain in fake mode.
8. **What if the AI or internet fails?**  
   The app shows a deterministic template fallback; calculations remain
   available. The backup is a local fake-mode demo and recorded screenshots.
9. **Is this financial advice?**  
   No. It is an educational prototype; it never makes the decision for the
   user and excludes many real-world factors.

## Final submission checklist

- [ ] GitHub repository and release branch/tag
- [ ] README with setup, architecture, screenshots, and limitations
- [ ] Deployed URL and successful live smoke-test output
- [ ] Requirements, user journeys, architecture, model, and formula docs
- [ ] Evaluation report with fixture/live status and bias-audit limitations
- [ ] User-feedback template and real feedback summary (if collected)
- [ ] Rehearsed demo and backup video/screenshots
- [ ] Slides outline: problem, architecture, deterministic math, demo,
      evaluation limits, privacy/safety, next steps
