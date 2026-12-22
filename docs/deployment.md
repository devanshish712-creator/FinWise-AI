# Deployment and rollback guide

FinWise AI is a synthetic-data educational prototype, not a production
financial service. It has no authentication or user isolation. Keep
`USE_FAKE_LLM=true`, expose synthetic data only, and do not enter real personal
or financial information.

## Hosting recommendation

**Recommended for this Docker-ready project: Render Free for a temporary
student demo.** It accepts the existing Dockerfile and has environment-variable
and health-check settings in its dashboard. A free instance spins down after
inactivity and its filesystem is ephemeral; it is suitable only when the
database contains synthetic data that can be reseeded. Do not rely on it for
persistent user data.

| Option | Advantages | Trade-offs for this project |
|---|---|---|
| Streamlit Community Cloud | Most direct Streamlit setup; deploys from GitHub. | Its documented secret workflow is `st.secrets`; this project reads environment variables. Free compute, persistence, and operational limits should be checked in the workspace before choosing it. |
| **Render (recommended)** | Uses this Dockerfile; dashboard configures environment variables, secrets, and health checks. Free web services are available. | Free instances sleep after 15 minutes idle; local files are lost on restart/sleep/redeploy. Free Postgres currently expires after 30 days. |
| Google Cloud Run | Docker deployment, scales to zero, environment variables and Secret Manager; a monthly free tier is available. | Requires a Google Cloud project, billing setup, Artifact Registry/deploy steps, and more operational configuration. |

Platform terms and prices change. Recheck the official pages before deployment:
[Streamlit Community Cloud deploy](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app),
[Streamlit secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management),
[Render free instances](https://render.com/docs/free),
[Render web services](https://docs.render.com/web-services), and
[Cloud Run pricing](https://cloud.google.com/run/pricing).

## Run locally with Docker Compose

Prerequisites: Docker Desktop with the Linux container engine running.

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps
Invoke-WebRequest http://localhost:8501/_stcore/health
```

Open `http://localhost:8501`. The named `finwise_data` volume preserves the
synthetic SQLite demo database across container restarts. Stop the app with:

```powershell
docker compose down
```

The image uses Python 3.11, runs as a non-root `finwise` user, binds to the
platform-provided `PORT` (8501 locally), has a health check at
`/_stcore/health`, and disables Streamlit usage-stat collection. Use
`docker compose logs -f finwise` to inspect startup errors.

### Run without Docker

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:FINWISE_DATABASE_URL = "sqlite:///finwise.db"
$env:USE_FAKE_LLM = "true"
python -m streamlit run finwise/app/main.py
```

The app creates the schema and seeds synthetic profiles when the selected
database is empty.

## Configuration and AI cost controls

Copy `.env.example` to `.env` for Compose. The default `USE_FAKE_LLM=true`
selects the local no-cost `FakeProvider`; it makes no external API request.
When `USE_FAKE_LLM=false`, configure `ANTHROPIC_API_KEY`,
`ANTHROPIC_MODEL`, and both model-specific prices below in the platform's
environment/secrets settings:

```text
FINWISE_LLM_INPUT_USD_PER_MILLION_TOKENS
FINWISE_LLM_OUTPUT_USD_PER_MILLION_TOKENS
```

Set the prices from the provider's current pricing page for the exact model.
If a value is missing or invalid, the app uses the template fallback and does
not send an API request. The live provider also has:

- a maximum 1,200 output tokens per request;
- at most 5 requests per minute and 25 requests per UTC day;
- a default estimated spend cap of USD 0.25 per process per UTC day
  (`FINWISE_LLM_DAILY_SPEND_CAP_USD`);
- a preflight reservation based on a conservative UTF-8 prompt-byte bound,
  protocol-overhead allowance, and the configured token prices;
  provider-reported token usage is reconciled after a successful response.

When a limit is reached, the AI explanation falls back to the local template;
all Python-calculated results remain available and unchanged. Failed provider
calls reserve the estimated maximum cost because the remote charge may be
uncertain.

**Important limit:** these in-app counters live in process memory and reset on
restart. They are not shared across replicas. Keep fake mode enabled on public
demos; if live mode is necessary, run one instance, set a provider-side billing
limit, and monitor provider usage. The in-app cap is a defense-in-depth
estimate, not a provider-enforced financial guarantee.

## Deploy the recommended Render demo

1. Push the project to a GitHub repository. The working directory must have a
   remote repository before Render can deploy it; none is configured in this
   workspace yet.
2. In Render, choose **New → Web Service**, connect the repository, and select
   the release branch (or the branch you intend to deploy).
3. Choose **Docker** as the runtime and keep the repository-root Dockerfile.
   The app binds to Render's `PORT` environment variable.
4. Set the health check path to `/_stcore/health`.
5. Add environment variables in the Render dashboard:

   ```text
   USE_FAKE_LLM=true
   FINWISE_DATABASE_URL=sqlite:////data/finwise.db
   ```

   Do not add a Claude key for the no-cost demo. Render Free has an ephemeral
   filesystem; on restart or sleep the database can be reseeded. SQLite is
   acceptable here only because the data is synthetic.
6. Deploy, wait for the service to become healthy, then run the live smoke
   script below. Record the resulting HTTPS URL in the submission checklist.

To persist data beyond a synthetic demo, provision managed PostgreSQL and set
`FINWISE_DATABASE_URL` to a secret connection string such as
`postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require`.
The image includes Psycopg 3. SQLAlchemy creates missing tables at startup;
the project has no migration workflow. Free Render Postgres has a limited
lifetime, so choose an appropriate paid/managed plan before relying on it.

## Post-deploy smoke test

Install the optional browser runner once:

```powershell
python -m pip install playwright
python -m playwright install chromium
```

Then check the service and each page:

```powershell
python -m scripts.smoke_test https://YOUR-SERVICE.onrender.com
```

The script checks the Streamlit health endpoint, opens the app in Chromium,
visits Profile, Dashboard, Simulator, Compare, and Learn, and fails on a page
render error. It uses no financial data and does not send an AI request.

## Rollback

1. In the hosting dashboard, stop or disable the affected service if it is
   exposing errors or unexpected behavior.
2. Select the most recent known-good deployment/revision and roll it back using
   the platform's deployment history. On Render Free, only the two most recent
   prior deploys are available for rollback.
3. Keep `USE_FAKE_LLM=true` while diagnosing provider or budget issues. Rotate
   `ANTHROPIC_API_KEY` in the provider and platform secret store if it may have
   been exposed; never paste it into logs or source control.
4. Run the smoke test against the rolled-back URL. Confirm the synthetic
   dataset loads, the disclaimer appears, and calculations work without AI.
5. If a database schema change caused the issue, restore from the database
   provider's supported backup before redeploying. This prototype does not
   provide migrations or production-grade backups.

## Deployment status

No live service has been deployed from this workspace: it has no configured
Git remote or hosting credentials. Docker Compose syntax can be checked
locally, but building/running the image requires the Docker engine to be
available.
