# ScoreVault walkthrough

Aim for 4 minutes 40 seconds including pauses. Use your own voice and camera unless excused. This is a rehearsal guide. Show each claim while it is true, using the new ID from the recording. Use only the actions actually demonstrated.

## Before recording

Start the session using [PAUSED.md](PAUSED.md). Sign in as teacher and set the browser to a comfortable zoom. Open the resource group, SQL Query Editor, the library container, the CIA and DIA run histories, GitHub and the successful Azure DevOps run in separate tabs. Keep credentials, signed URLs, account panels and unrelated notifications off screen. Use Activity to show safe URIs. Panopto Capture is preferred. Rehearse with the original practice files in `demo/`.

| Field | Value for this rehearsal |
| --- | --- |
| Title | Window Light |
| Composer | ScoreVault Studio (AI-assisted) |
| Instrument, genre, level and key | Piano, Study, 2, C major |
| Practice notes | Play the last bar more softly than the first. |
| Sheet music | Window-Light.pdf, Original work, Everyone |
| Rights reference | AI-assisted teaching example, study 01 |
| Demonstration | Window-Light.mp4, Original recording, Teacher only |
| Recording reference | Synthesised practice track, study 01 |

## 0:00–0:18 · The teaching problem

*Open on camera with the library visible.*

“I’m Bowen Lai. My students need this score, but the demonstration is private. Can a student read the music and the teacher’s instructions without gaining access to the recording? I’ll test that in ScoreVault.”

## 0:18–1:02 · Create and retrieve

*Choose the two files, set the audiences and save. Point to the returned ID. Use Refresh, select the title and open Activity. Expand a row to show the two URIs.*

“Here’s Window Light. The sheet is for everyone. The recording is for the teacher. Each has a separate rights reference. The first POST creates the score and returns 201. The second attaches the video to that ID. Refresh lists all scores. Selecting this title fetches just one. Here are the two GET paths, with the Function and Logic App addresses.”

## 1:02–1:55 · Follow one ID through Azure

*Show Azure resources, the CIA run, SQL row and both Blob paths. Return to the same title and choose Check files.*

“Azure Storage hosts the site. Follow the ID through the create workflow. The Logic App inserts a pending SQL row, writes the PDF to Blob Storage, then publishes the row. This keeps unfinished scores out of the student catalogue. Here are the two paths in SQL and the actual files. My first advanced feature uses Azure Functions. Check files reads the stored bytes and compares them with the upload hashes. It can detect a different file even if its size is identical.”

## 1:55–2:49 · Test the learner experience

*Play the clip as teacher. Switch to reader. Translate the note before opening the PDF. Show both languages. Request the clip, then open Activity and select File access.*

“The teacher can play this clip. Now I’m a reader. My second advanced feature is Azure AI Translator. It reads the saved instruction. Here, the last bar should be softer than the first. I can see both languages while I practise from the PDF. What about the recording? The same video request returns 403. The function checks each file separately. An allowed viewer gets a read link to one file for two minutes.”

## 2:49–3:37 · Verify the update and deletion

*Sign back in privately. Edit level 2 to 3 and reselect the title. Delete only this new score. Show Activity, DIA, the same SQL query and the refreshed container.*

“Back as teacher, I’ll change the level from two to three. PUT replaces the editable fields and keeps both files. A fresh GET confirms level three. I’ll now delete this score. DELETE returns 204. Reading that ID again gives 404. The workflow first hides the record, then removes both files before deleting the row. That order lets me verify the result straight away. Here’s the empty query result and the refreshed container.”

## 3:37–4:04 · Trace the release

*Match the GitHub commit to the successful Azure DevOps run. Show the tests, artifact and release verification.*

“This GitHub commit triggered the Azure DevOps build. The release checked six workflow routes, ran service tests and tested the interface at desktop and phone widths. It published five site files and read each one back from Azure Storage to verify the deployment.”

## 4:04–4:40 · Reflect and acknowledge assistance

*Return to camera. Explain why the design changed and acknowledge the actual help you used.*

“For one studio, I simplified CW1’s ScoreShelf to one teacher and one edition per score. That keeps permissions clear but loses individual grants and version history. Checking files adds a read, so it runs on demand. For longer videos I’d verify direct uploads in the background. DeepSeek helped with early code. OpenAI Codex helped review requirements, implement, deploy and test the system, and prepare the examples and walkthrough.”

## Query for the recording

Replace the example number with the ID just returned by Create. Keep the same query visible before and after deletion.

```sql
DECLARE @id int = 6;
SELECT id, title, difficulty, status, score_access, video_access,
       score_blob_path, video_blob_path, score_bytes, video_bytes
FROM dbo.scores WHERE id = @id;
```

The stored run report provides an independent check of the two downloaded files. The follow-up 404s concern the active endpoints. Do not claim physical erasure of Azure backups, user-specific identity, unlimited upload size or per-version history.
