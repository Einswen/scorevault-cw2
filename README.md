# ScoreVault — a shared practice studio

COM682 CW2. A teacher–student practice platform for **five-line staff notation**: share scores and demonstration videos, bind students to a teacher, set homework with annotations, receive assignments on a notification page, and hand in a performance video. A metronome and a tuner live in the top bar.

> This release replaces the earlier one-teacher/reader library with the 《一起练琴》-style teaching workflow. The score CRUD (Azure SQL + Blob + Logic Apps) is reused; a teaching layer adds accounts, bindings, assignments, submissions and notifications.

## Live site

<https://stscorevaultb01089110.z55.web.core.windows.net/>

Demo accounts (password for all three: `Practice2026!`):

| Role | Email | What to look at |
| --- | --- | --- |
| Teacher | `ms.lin@scorevault.local` | Studio → join requests, homework, submissions and feedback |
| Student | `wei@scorevault.local` | Studio → assignments, notification page, submit a performance |
| Administrator | `admin@scorevault.local` | Admin desk → edit or delete any score; everyone's accounts |

Library browsing works signed out. The API and SQL database can be paused between sessions — see [docs/PAUSED.md](docs/PAUSED.md).

## What the product does

- **Accounts and roles** — teacher, student, administrator. `users` rows live in `dbo.classroom` with PBKDF2 password hashes; the API returns a signed 30-day bearer token (HMAC-SHA256, `SESSION_SECRET`).
- **Share scores** — any signed-in user uploads a PDF/image staff score and optional demonstration video. The uploader can edit or delete their own score; the administrator can edit or delete anyone's. (Teachers also keep access to the old pre-2026 rows that have no owner.)
- **Bind to a teacher** — a student enters the teacher's email to send a request; the teacher accepts or declines in Studio. Notifications are created for both sides.
- **Homework with annotations** — the teacher opens a score → “Assign as homework”, chooses a bound student, writes an annotation and a due date. The student sees it on Notifications and in Studio.
- **Performance hand-in** — the student opens the assignment, sees the annotation and staff score, uploads one MP4/WebM performance (≤12 MiB). The teacher plays it from Studio and sends feedback. The submission link is a two-minute, read-only SAS for that single object.
- **Notifications** — assignment, submission, feedback and binding events. Mark one or all as read; clicking a notification opens the related assignment.
- **Metronome** — Web Audio click, 40–220 BPM, 2/3/4/6 beats per bar, accent on beat one, tap tempo.
- **Tuner** — microphone pitch detection (autocorrelation) with note name, frequency and cents meter. Audio is processed in the browser and never uploaded.
- **Staff notation only** — the library is seeded with two Public-domain Wikimedia Commons pairs (Ave Maria · Schubert; Ogrodzie Oliwny · E minor) with a staff PDF and a synchronised keyboard demo video. Sources and licences are in `../CW2_需求分析/候选素材/来源与许可.md`; the score page shows the rights basis.
- **Translator** — the “Translate notes” control on a score page calls the Azure AI Translator-backed Function for the saved description.

## Azure architecture

| Piece | Role |
| --- | --- |
| Azure Storage static website (`$web`) | the five-file frontend |
| Azure SQL `dbo.scores` | score metadata, rights basis, audience, file manifests |
| Azure SQL `dbo.classroom` | users, bindings, assignments, submissions, notifications (one row per record; `kind` + JSON `payload`, optional file columns) |
| Azure Storage `library` (private) | score PDFs, demo videos, student performance videos |
| Logic Apps (Switzerland North) — 6 score workflows RAA/CIA/RIA/UIA/DIA/VUP | score CRUD + score/demo upload |
| Logic Apps — 6 classroom workflows `classroom_raa/cia/ria/uia/dia/upload` | teaching-layer CRUD and submission file upload |
| Azure Functions (Python) — `catalogue`, `auth`, `teaching`, `translate`, `stats` | HTTP API, ownership checks, SAS issuing, password hashing, tokens, translation |
| Azure AI Translator | advanced feature: translates the saved practice notes |
| Azure DevOps pipeline + GitHub | CI build and site/function release (see `pipeline/azure-pipelines.yml`) |

New: `functions/auth/__init__.py`, `functions/teaching/__init__.py`, `functions/shared/accounts.py`, `functions/shared/classroom.py`, `scripts/workflows_classroom.py`, `scripts/deploy_classroom.py`.
The old `TEACHER_HASH` studio key still opens the scores endpoints for compatibility, but the UI is account-based.

### API map (`/api` prefix)

Scores: `GET/POST /scores`, `GET/PUT/DELETE /scores/{id}`, `POST /scores/{id}/video`, `GET /scores/{id}/{score|video}`, `GET /scores/{id}/check`, `GET /stats`, `POST /translate`.

Teaching: `POST /auth/register | /auth/login`, `GET /auth/me`, `GET /teaching/users`, `GET|POST /teaching/bindings`, `PUT|DELETE /teaching/bindings/{id}`, `GET|POST /teaching/assignments`, `PUT|DELETE /teaching/assignments/{id}`, `GET|POST /teaching/submissions`, `PUT /teaching/submissions/{id}`, `GET /teaching/submission-video/{id}`, `GET /teaching/notifications`, `PUT|DELETE /teaching/notifications/{id}`.

`frontend/api.json` records the score and classroom map used by the CI contract check.

## Reproduce and deploy

- `.venv/bin/python scripts/workflows.py` regenerates the six score workflow definitions; `scripts/workflows_classroom.py` regenerates the six teaching ones.
- `.venv/bin/python scripts/deploy_workflows.py [--apply]` updates the score workflows; `.venv/bin/python scripts/deploy_classroom.py [--apply]` creates/updates the classroom workflows (reuses the SQL and Blob connections).
- `.venv/bin/python scripts/publish_functions.py --apply` zips the functions + Linux dependencies, uploads a private release, sets the `*_URL` settings and `SESSION_SECRET`, then deploys the package.
- `.venv/bin/python scripts/deploy_site.py frontend` publishes the five static files.
- `node pipeline/build.cjs` validates the artifact: syntax, duplicate IDs, the six score HTTP contracts, the classroom definitions and the five-file allowlist.
- `PYTHONPATH=functions:functions/.python_packages/lib/site-packages .venv/bin/python -m unittest discover -s tests -v` runs offline contract tests.
- Schema: `sql/schema.sql` (applied with `.venv-sql/bin/python scripts/apply_schema.py`; adds `dbo.classroom` and `scores.owner_id` idempotently).

## Scope and limits

Uploads have basic format/size checks (score ≤6 MiB, video ≤12 MiB because JSON base64 passes through the Function). No malware scanning. Rights references are what the uploader asserts, not legal verification. One submission is accepted per assignment (no resubmission). Announcements are only stored for the recipient; there is no e-mail. Only demo with non-sensitive content.

## AI assistance and sources

DeepSeek (this session) implemented the teaching layer, new UI and deployment; earlier iterations were assisted by OpenAI Codex. The student should check the implementation and present the demonstration in their own words.

- Ulster University (2026) *COM682 Cloud Native Development, Coursework 2 brief and assessment rubric*, and *Module Guide 2026–27*. [Blackboard course](https://learning.ulster.ac.uk/ultra/courses/_415226_1/outline).
- Microsoft: [Logic Apps request triggers](https://learn.microsoft.com/en-us/azure/logic-apps/logic-apps-http-endpoint), [logic apps error handling](https://learn.microsoft.com/en-us/azure/logic-apps/error-exception-handling), [scoped Blob SAS](https://learn.microsoft.com/en-us/azure/storage/blobs/sas-service-create-python), [workflow security](https://learn.microsoft.com/en-us/azure/logic-apps/set-up-security-permissions).
- Wikimedia Commons: File:Ave Maria F.Schubert C major.pdf / .webm; File:Ogrodzie Oliwny E minor.pdf / .webm — Public domain.
