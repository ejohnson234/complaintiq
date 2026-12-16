# complaintiq
Financial services analytics platform leveraging statistical forecasting, predictive modeling, and risk intelligence to analyze consumer complaints and support data-driven service recovery.

## Milestone 1 · Complaint analytics

React, TypeScript and Vite serve five views over FastAPI and PostgreSQL 16. The screenshot uses **synthetic** data. It demonstrates the workflow and makes no claims about actual financial institutions.

![Executive overview using the synthetic fixture](docs/overview.png)

### Local development

Use Python 3.12, Node 24 and Docker with Compose v2. Run commands from the repository root. On Linux use the following first-time setup.

```bash
python3 -m venv .venv
source .venv/bin/activate
cp -n .env.example .env
```

On Windows PowerShell use these equivalents.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Set POSTGRES_PASSWORD in .env to a unique random alphanumeric value before first database startup. Keep this file private. Compose initializes the password only on a new volume. The development database binds only to loopback on port 5432. Both shells then use the same commands.

```sh
python -m pip install -r requirements.txt
npm --prefix frontend ci
docker compose up -d --wait
python -m app.db
python -m app.ingest fixture
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

In a second terminal run `npm --prefix frontend run dev`. Open http://localhost:5173 and http://localhost:8000/docs. For forwarded previews set PREVIEW_HOST to the exact frontend hostname in .env before starting Vite. VITE_PROXY_TARGET overrides the API destination. Browser requests use relative /api paths. CORS_ORIGINS takes comma-separated origins for direct API access. Do not expose these development servers to untrusted networks. They have no application authentication, TLS termination or rate limits.

Stop both servers with Ctrl+C and run `docker compose down` to retain the volume. Restart with Compose and the two server commands. Reapply the idempotent SQL migration after schema changes. Skip ingestion to keep the last active dataset.

### Refresh and analyze

Use one of these commands to replace the active snapshot. Large downloads require space for the archive, database and temporary copies. The CLI streams the CSV and keeps accepted IDs and quarantined row offsets in memory.

```sh
python -m app.ingest download
python -m app.ingest /path/to/complaints.csv.zip --as-of 2026-12-01
python -m app.ingest /path/to/complaints.csv --as-of 2026-12-01
python -m app.ingest fixture
```

Replace the example date with the actual extract date. Local paths are for official CFPB files only. Source authenticity and complete coverage must be independently verified. Refresh the browser after a load. The SQL aggregation and forecast evaluation run on each overview request.

| GET path | Purpose |
| --- | --- |
| /api/health | Process liveness |
| /api/ready | Active snapshot and accepted count reconciliation, otherwise 503 |
| /api/v1/quality | Full manifest including checksum, counts and coverage |
| /api/v1/overview | Issues, monthly counts, product mix, trends and model evaluation. Optional product (All, Cards, Deposits) and exact issue |
| /api/v1/groups | Company, state, product and issue totals with timely counts. Supply snapshot from overview meta.id, same filters, optional search and zero-based offset. Pages contain up to 15 groups |

### Verify

With PostgreSQL running, run `python -m pytest -q` (isolated temporary schemas), `npm --prefix frontend run check` and `npm --prefix frontend run build`. With both servers running against the unfiltered fixture, run the optional browser test.

```sh
python -m pip install playwright==1.62.0
python -m playwright install chromium
python tests/browser.py
```

[Data contract, analytical methods and milestone status](docs/methodology.md)
