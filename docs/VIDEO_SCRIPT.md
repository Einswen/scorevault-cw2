# ScoreVault studio walkthrough (≤5 minutes)

Use your own voice and camera unless excused. Keep to about 4 minutes 40 seconds. This replaces the earlier reader/teacher script: the app is now a 《一起练琴》-style practice studio.

## Before recording

- Start the resources with [PAUSED.md](PAUSED.md); open the site and sign in as the teacher — read the account from the local `../CW2_演示账号.txt` (never shown in the app).
- Open tabs: resource group, Azure SQL Query Editor (tables `dbo.scores` and `dbo.classroom`), storage `library` container, the Logic Apps run history (one score CIA, one classroom CIA), the Function app → Functions, Azure AI Translator, GitHub and a green Azure DevOps run.
- For the live upload use the local folder `../CW2_录屏包/演示上传素材/`: `01_曲谱_Minuet_in_G_BWV_Anh_114.pdf` + `02_演示视频_...mp4` for the teacher upload, and `03_演奏者视频_模拟学生提交.mp4` for the student hand-in (all Public domain from Wikimedia Commons). Its `说明_录屏时怎么用.txt` has the exact form values.
- Sign in with the local demo accounts file. Passwords stay off screen. Do not show SAS query strings or app settings.

## Recording beats

| Time | What to show and say |
| --- | --- |
| 0:00–0:20 | Camera on. “I am Bowen Lai. ScoreVault is a shared practice studio for teachers and students: staff scores, annotations, demonstration videos and performance hand-ins — plus a metronome and tuner.” Show the library. |
| 0:20–0:45 | Architecture in one breath: static site → Azure Function → Logic Apps → Azure SQL + private Blob; Translator; GitHub → Azure DevOps. |
| 0:45–1:40 | Teacher: **Upload a score** → fill title, composer, level, rights basis, rights reference → pick the staff PDF (and optional demo video) → publish → the new ID and detail page. Then **Edit** a field. Sign in as Administrator → Admin desk → **Edit/Delete** any score. Say: owners manage their own scores; an administrator can edit or delete anyone's. |
| 1:40–2:10 | Student signs in → Studio → enters the teacher's email → request. Teacher Studio → **Accept**. Both sides get notifications. |
| 2:10–2:50 | Teacher opens a score → **Assign as homework** → choose Wei, write an annotation, set a due date → send. Mention that the assignment is stored in `dbo.classroom` with `kind=assignment`; the student gets a notification. |
| 2:50–3:40 | Student opens Notifications → assignment → reads the annotation → **Open the staff score** → watches the demo → returns → uploads `wei-ave-maria.webm` as their performance → the submission appears. Say it is stored privately in the `library` Blob container and served only through a two-minute SAS. |
| 3:40–4:05 | Teacher Studio → **Watch the performance** → play → type feedback → send. Student notification carries the feedback. |
| 4:05–4:25 | Top bar **Metronome** (start, beat accents, BPM) and **Tuner** (start mic, note and cents). “These are browser Web Audio extras, not Azure services.” Then **Translate notes** on a score — Azure AI Translator. |
| 4:25–4:45 | Azure evidence: the score CIA run inserts the SQL row, writes Blob, publishes; the classroom workflows store users/bindings/assignments; Functions perform auth, ownership and SAS. Show the green pipeline. |
| 4:45–4:55 | CW1 difference in one sentence: “CW1 defined users, rights and access grants; CW2 implements the teacher–student flow those grants were designed for.” State one limitation (one submission per assignment, no e-mail notifications). |

## After recording

Run `.venv/bin/python scripts/live_check.py` (or the new studio check), and stop the session with the PAUSED controls. Keep recorded files and the submission copy together under `CW2_录屏包/`.
