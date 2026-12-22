# FinWise AI v1.0.0

## Release summary

Initial student-project prototype for synthetic, INR-based financial
decision-support demonstrations.

## Included

- Profile, Dashboard, Simulator, Compare, and Learn Streamlit pages.
- Deterministic Python metrics, EMI calculations, and scenario projections.
- SQLAlchemy persistence with SQLite by default and PostgreSQL URL support.
- Reproducible synthetic personas and history.
- Structured explanation validation, neutral-scope guardrails, and a fixed
  fallback.
- No-cost `FakeProvider` mode enabled by default.
- Opt-in Anthropic provider with request-rate, daily-request, output-token,
  and process-local estimated-spend limits.
- Dockerfile, Compose configuration, health checks, and deployment guide.
- Offline evaluation and post-deploy browser smoke-test script.

## Known limitations

- Synthetic data only; the app has no authentication, user isolation, or
  production privacy controls.
- The in-app live-LLM budget is process-local, resets on restart, and is not
  shared across replicas. Keep fake mode enabled on public demos and configure
  a provider-side spending limit before any live use.
- Live model quality has not been evaluated. The offline fixture metrics are
  not evidence of live accuracy or fairness.
- SQLite persistence depends on host storage; free platforms may discard local
  files. Use managed PostgreSQL if persistence is required.
- No cloud deployment is included in this workspace; a Git remote and hosting
  account are required.

## Verification state

The annotated `v1.0.0` tag is created locally on `release/v1`. The workspace
has no Git remote, so the tag has not been pushed. The Docker engine was
unavailable during this work, and no hosting account or live URL was provided;
the image build and live deployment remain unverified.
