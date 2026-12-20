# ScoreVault

A teacher may want to share a piano part while keeping the recorded demonstration private. ScoreVault keeps those decisions independent, even when both files belong to the same score. Students can translate the teacher's saved instructions without editing them.

## Try the existing deployment

The [Azure website](https://stscorevaultb01089110.z55.web.core.windows.net/) is static. The API and database are intentionally offline between recording sessions. See [session controls](docs/PAUSED.md) before using it. The [walkthrough](docs/VIDEO_SCRIPT.md) follows a single original exercise from publication to deletion.

Open in reader mode. Use **Teacher sign in** for writes. The teaching prototype uses one high-entropy studio key, verified on the server against a SHA-256 digest. The page holds it in memory until you switch to reader or reload. It never belongs in a URL, commit, video or issue. Use only demonstration materials.

## The request path

1. Azure Storage serves five public assets from the static website. The browser uses HTTPS on `https://func-scorevault-b01089110.azurewebsites.net/api`.
2. An HTTP-triggered Python Azure Function checks the session, request structure, media type, size and independent rights references. It calls signed Logic Apps endpoints held in application settings. Open **Activity** to compare teacher and reader requests. Expand a row for the Function URI and, where available, the unsigned Logic App URI and run ID. The Changes and File access filters isolate writes and permission decisions.
3. The six Logic Apps in Switzerland North execute the operations below. The SQL V2 connector reads and writes Azure SQL in Denmark East. The Blob connector writes binary content to the private `library` container. A score is only visible to readers after the Blob write and the SQL publication step succeed.
4. For a file request the Function reads the current policy through RIA, checks the recorded path and Blob length, and issues a read-only, HTTPS, two-minute SAS for that single object. Readers cannot obtain teacher-only links. Links already issued remain valid until expiry or deletion. Authorization events go to the Function logs.
5. **Check files** lets a teacher compare the two uploaded objects with their SQL manifests before sharing. An HTTP function fetches one row through RIA, reads the private bytes and checks both length and the full SHA-256 value recorded at upload. A missing object or a different file of the same length is reported separately. This on-demand check costs an extra read per object and describes the files at check time.
6. The statistics Function reads published rows through RAA. Translation fetches the saved note or title through RIA and sends only that text to Azure AI Translator. A learner can keep both languages visible when opening the PDF. The browser rejects a translation of a different revision of the note and clears the result when the score or language changes. Translator credentials stay on the server.

| Method and path after /api | Workflow | Result |
| --- | --- | --- |
| GET /scores | RAA | Published collection, newest first. Teacher sees unfinished rows too. |
| POST /scores | CIA | 201 after the score file and metadata are stored |
| GET /scores/{id} | RIA | One record or 404 |
| PUT /scores/{id} | UIA | Replace editable metadata and access choices, retaining the files |
| DELETE /scores/{id} | DIA | Mark pending, remove both files, delete row, then 204 |
| POST /scores/{id}/video | VUP | Attach one demonstration. Repeated attachment returns 409. |
| GET /scores/{id}/score or /video | RIA + Function | Scoped link, 403 for a restricted file or 409 for unverified legacy media |
| GET /scores/{id}/check | RIA + Function | Teacher-only integrity report for this upload. Includes paths and hashes, no access links |
| GET /stats | RAA + Function | Live catalogue counts by instrument, rights basis and available media |
| POST /translate | RIA + Translator | Translate saved notes by ID into Chinese, English, French or Spanish |

## Reproduce and verify

This checkout targets an existing Azure resource group with configured SQL and Blob API connections. It does not recreate the subscription, developer credentials or DevOps service connection. The old infrastructure bootstrap is historical. The workflow generator and release tools are separate from the recording controls.

- `node pipeline/build.cjs` checks JavaScript, required DOM IDs, the route contract against all six workflows, and the public artifact allowlist. It writes `.local/site`.
- `python3 scripts/workflows.py` regenerates the checked-in definitions. `.venv/bin/python scripts/deploy_workflows.py` compares them with source. Pass `--apply` only when updating the six existing workflows.
- On this Mac, `PYTHONPATH=functions:functions/.python_packages/lib/site-packages .venv/bin/python -m unittest discover -s tests -v` runs offline contracts. On another computer use Python 3.11, install `functions/requirements.txt` into an isolated environment, and use `PYTHONPATH=functions`.
- `node tests/ui.cjs` runs browser fixtures with Playwright and Chromium available. Set `CHROMIUM_PATH` to select a local browser. Pass `--live` for the deployed site. The live UI test verifies the deployed static files before using the local teacher key and makes no catalogue changes.
- `.venv/bin/python scripts/live_check.py` reads the online catalogue. With `--exercise`, it creates a uniquely named study, verifies the two downloads against the original bytes, checks access, translates a note and cleans up its own record. See the [redacted Azure run](docs/azure-check-2026-12-17.json).
- The configured build uses a private GitHub repository and the Azure DevOps Default pool. Launch `scripts/agent_once.sh` on the configured Mac for one reviewed main commit. Set `NODE_PATH` to the local modules directory containing Playwright (defaults to `.local/node_modules`) and set `CHROMIUM_PATH` if using a browser other than the installed Microsoft Edge. The release runs offline desktop and mobile checks before publishing. The pipeline validates, publishes the five-file artifact and deploys only when that revision matches the agent's approved commit. Other builds publish the artifact without the release.
- `scripts/cloudshell_deploy_functions.sh` is the local Linux-package build and publish script for the configured Mac. It uses Python 3.11 manylinux wheels. A private Function package URL is issued for 120 days from publication. Refresh it before that expiry for later sessions. It is separate from the two-minute media links.

## Scope and limits

The CW1 proposal included per-user grants and unlimited media versions. This coursework implementation uses one teacher, public readers, one score and one optional clip per record. One row keeps demonstration and score policies separate. The rights references describe what the uploader asserts. They are not legal verification. Uploads have basic format and size checks. The integrity report compares stored bytes with upload hashes. Neither control scans for malware. New scores are limited to 6 MiB and clips to 12 MiB because uploads pass through the workflow as base64. Larger uploads would benefit from direct scoped writes followed by verification. The catalogue retrieves up to the configured connector pagination threshold of 5,000 rows and filters in the browser. Concurrent edits remain last-write-wins. An interrupted cross-service operation may require operator cleanup in run history. Only use the demo with non-sensitive content.

## AI assistance and sources

DeepSeek assisted with the earlier implementation. OpenAI Codex assisted with reviewing the assessment, revising the software and deployment scripts, generating the practice score and synthesised clip, running tests and drafting the walkthrough. The student should check the implementation and present the demonstration in their own words, acknowledging the actual assistance used.

- Ulster University (2026) *COM682 Cloud Native Development, Coursework 2 brief and assessment rubric*, and *Module Guide 2026–27*. [Blackboard course](https://learning.ulster.ac.uk/ultra/courses/_415226_1/outline).
- Microsoft (n.d.) [Request triggers and relative paths](https://learn.microsoft.com/en-us/azure/logic-apps/logic-apps-http-endpoint), [error handling and runAfter](https://learn.microsoft.com/en-us/azure/logic-apps/error-exception-handling), [scoped Blob SAS with Python](https://learn.microsoft.com/en-us/azure/storage/blobs/sas-service-create-python) and [workflow security](https://learn.microsoft.com/en-us/azure/logic-apps/set-up-security-permissions). Accessed 17 December 2026.
