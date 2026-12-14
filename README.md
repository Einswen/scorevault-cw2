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
| `functions/` | Python Function App (stats + translate) |
| `pipeline/azure-pipelines.yml` | Azure DevOps build/deploy pipeline |
| `infra/` | Deployment scripts/templates |
| `docs/PLAN.md` | Rubric-first execution plan |

## Status

- [x] Requirements reviewed (`COM682_CW2_要求/`)
- [x] Front end, SQL schema, Functions, pipeline drafted
- [ ] Azure resources provisioned
- [ ] Logic Apps CRUD verified end-to-end
- [ ] CI/CD green
- [ ] Video recorded
