# CW2 evidence map — ScoreVault studio

| Rubric | What the viewer can verify | Where to look |
| --- | --- | --- |
| Implementation 35% | Upload a staff score (CIA) → appears in the library (RAA) → open it (RIA) → edit (UIA) → delete (DIA). Teacher binds a student, sets an annotated assignment; student sees the notification and uploads a performance; teacher watches it and sends feedback. | Library, Studio, Notifications, Modal forms |
| Azure resources 35% | Same score ID in Logic Apps run history, the SQL `dbo.scores` row, the private Blob `library/{id}/score/...` and `library/{id}/video/...`. Teaching records appear as `dbo.classroom` rows (`kind` = user / binding / assignment / submission / notification). GitHub commit → successful Azure DevOps run. | Portal, SQL editor, run history, pipeline |
| Advanced features 20% | Azure Functions: auth/ownership, SAS issuing, statistics, translate. Azure AI Translator: **Translate notes** on the score page. Metronome and tuner are client-side Web Audio extras, not counted as Azure services. | Score page, top bar, Function app |
| Presentation 10% | Explain the teacher–student problem, show every feature working, compare with CW1 and name a concrete limitation. One personal video, ≤5 minutes. | [docs/VIDEO_SCRIPT.md](VIDEO_SCRIPT.md) |

The official brief and the 2026–27 handbook govern the assessment. See [VIDEO_SCRIPT.md](VIDEO_SCRIPT.md) and [PAUSED.md](PAUSED.md).
