# Paused for cost (2026-12-14)

Stopped to preserve the Azure for Students credit while not recording:

| Resource | Action | Notes |
|---|---|---|
| Azure SQL Database `scorevault` | **Deleted** | Only fixed monthly charge in the solution. Server `sql-scorevault-b01089110` kept (free). |
| Function App `func-scorevault-b01089110` | **Stopped** | Consumption (Y1) has no idle cost; stopped to avoid accidental runs. |

Kept (no meaningful idle charge / free tiers):
- Storage `stscorevaultb01089110` (LRS, static site + blobs ~2 MB)
- 6 Logic Apps Consumption workflows (pay per run, idle = 0)
- Translator F0 (free tier)
- App Service Plan `SwitzerlandNorthLinuxDynamicPlan` (Y1 consumption, no base fee)
- Azure DevOps + self-hosted agent (free; agent runs on the Mac)
- Application Insights (pay per GB ingested)

## Backups before pause
- Schema: `sql/schema.sql`
- Rows: `sql/backup/scorevault-scores-20261214.json` (4 rows; ids 2–5)
- Blobs in `scores`/`videos` containers were **not deleted** (`scores/2/moonlight.pdf`, `videos/2/moonlight-demo.mp4`).
- BACPAC export was attempted but failed while the DB was deleted; JSON dump is the authoritative backup.

## To resume
From the repo root:

```bash
./scripts/resume_after_pause.sh
```

This recreates the Basic SQL DB, applies `sql/schema.sql`, restores the 4 rows from JSON, and starts the Function App. Self-hosted agent: if it is not running, `cd .agent && ./run.sh`.
Then verify the frontend (https://stscorevaultb01089110.z55.web.core.windows.net/) and take the video.
