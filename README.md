# ScoreVault — COM682 CW2

Cloud-native sheet music & demo-video library, implemented on Azure for COM682 Coursework 2.

## Architecture

```
Browser (static SPA, Blob $web)
   │  fetch JSON
   ▼
Azure Logic Apps (Consumption)
   RAA  GET    /scores            list + filter
   CIA  POST   /scores            create (+ file → Blob)
   RIA  GET    /scores/{id}       read one
   UIA  PUT    /scores/{id}       update
   DIA  DELETE /scores/{id}       delete (+ Blob cleanup)
   VUP  POST   /scores/{id}/video attach demo video
   │ SQL connector          │ Blob connector
   ▼                        ▼
Azure SQL (dbo.scores)      Blob: scores/ videos/
   
Azure Functions (advanced #1): /api/stats, /api/translate
Azure AI Translator (advanced #2): metadata translation
Azure DevOps Pipeline (GitHub) → build → deploy static site
```

## Layout

| Path | Purpose |
|---|---|
| `frontend/` | Static SPA (HTML/CSS/JS) |
| `sql/schema.sql` | Azure SQL schema |
| `api/` | Logic App workflow definitions (generated) |
| `functions/` | Python v1 Function App (stats + translate) — HTTP functions use `type: http`, output name `$return` |
| `infra/workflows/` | Deployed Logic Apps workflow definitions (raa/ria/uia/dia/cia/vup) |
| `pipeline/azure-pipelines.yml` | Azure DevOps build/deploy pipeline |
| `infra/` | Deployment scripts/templates |
| `docs/PLAN.md` | Rubric-first execution plan |

## Status

- [x] Requirements reviewed (`COM682_CW2_要求/`)
- [x] Azure resources provisioned (Azure for Students, `rg-scorevault-cw2`)
- [x] Logic Apps CRUD verified end-to-end (raa/cia/ria/uia/dia/vup)
- [x] Azure Functions (stats + translate) deployed and verified (Python v1 model)
- [x] CI/CD pipeline green in Azure DevOps (`bowenlai-scorevault/ScoreVault`, build 4 succeeded)
- [x] Front end live at https://stscorevaultb01089110.z55.web.core.windows.net/ (search/filter, Stats button, Translate button, Blob SAS file/video links)
- [x] DELETE cascades to Blob objects; PUT refreshes `updated_at`
- [ ] Video recorded and submitted (paused for cost on 2026-12-14; see docs/PAUSED.md — run scripts/resume_after_pause.sh before recording)
