# ScoreVault walkthrough

Aim for 4 minutes 40 seconds including pauses. Use your own voice and camera unless excused. This is a rehearsal guide. Show each claim while it is true, using the new ID from the recording. Use only the actions actually demonstrated.

## Before recording

Start the session using [PAUSED.md](PAUSED.md). Sign in as teacher and set the browser to a comfortable zoom. Open the resource group, SQL Query Editor, the library container, the CIA and DIA run histories, GitHub and the successful Azure DevOps run in separate tabs. Keep credentials, signed URLs, account panels and unrelated notifications off screen. Use Activity to show safe URIs. Panopto Capture is preferred. Rehearse with the original practice files in `demo/`.

| Field | Value for this rehearsal |
| --- | --- |
| Title | Window Light |
| Composer | ScoreVault Studio (AI-assisted) |
| Instrument, level and key | Piano, 2, C major |
| Practice notes | Play the last bar more softly than the first. |
| Sheet music | Window-Light.pdf, Original work, Everyone |
| Rights reference | AI-assisted teaching example, study 01 |
| Demonstration | Window-Light.mp4, Original recording, Teacher only |
| Recording reference | Synthesised practice track, study 01 |

## 0:00–0:20 · Start with the teaching problem

*Camera on. Show the library.*

“A teacher wants to share a piano exercise with everyone but keep its demonstration private. A shared folder makes it easy to send both files to the wrong audience. I’m Bowen Lai. I’ll show how ScoreVault handles those two decisions on the same piece of music.”

## 0:20–1:08 · Create and retrieve

*Choose New score. Add the PDF first to fill the title. Enter the values above, save and point to the new ID. Refresh, search for Window Light and select the matching title. Open Activity.*

“The sheet and recording have different rights references and audiences. The first POST creates the score. Its workflow inserts a pending SQL row, writes the PDF to Blob Storage and marks the row ready before returning 201. A second POST attaches the video. Refresh retrieves the collection. Selecting this title makes a separate GET for its ID. Here are the Azure endpoints and the response times from this session.”

## 1:08–1:55 · Show the Azure evidence while the record exists

*Show the group, the successful CIA run, the SQL result and both Blob paths. Point to one matching ID across all three.*

“Azure Storage hosts the website. These Logic Apps run the SQL and Blob operations. Here is the create run. Follow the same ID to the database. SQL holds paths, byte counts and the two access choices. The files sit in a private container. This lets the catalogue load text without transferring every recording.”

## 1:55–2:45 · Demonstrate the two advanced services

*Play the private clip as teacher. Open Insights. Switch to reader, open the PDF, try the video and translate the note. Leave the original visible.*

“My first advanced feature is Azure Functions. It counts published scores by instrument, and it checks access for each file. As a teacher I can play this clip. As a reader I can open the sheet, but the same video request returns 403. An allowed request gets a two-minute link for just that file. My second feature is Azure AI Translator. It reads this saved practice instruction and displays the translation alongside the original.”

## 2:45–3:37 · Update, verify and delete

*Sign in with the masked key field. Change level 2 to 3. Select the title again. Delete it. Open Activity, the DIA run, the SQL query and the refreshed container.*

“PUT changes the level. A fresh GET confirms the saved value. Delete marks the record pending, removes the files and then deletes the SQL row. Here is the 204 response and the follow-up 404. The workflow shows both delete actions. Running the same query now returns no record, and refreshing the container removes this ID’s folder.”

## 3:37–4:08 · Show the delivery chain

*Show the matching commit in GitHub and Azure DevOps. Open the successful run, the test output, the published artifact and the deployment verification.*

“This commit triggered the front-end build on my self-hosted Azure DevOps agent. The build compares six HTTP routes with the workflow definitions, checks the service contracts and publishes five public files. For this approved revision, the release also reads the files back from Storage and checks that their bytes match.”

## 4:08–4:40 · Explain changes and acknowledge assistance

*Return to camera and the library.*

“CW1 proposed per-user grants and multiple editions. For one teaching studio, I kept one score and one clip per record, with a teacher key and separate file policies. PUT and synchronous deletion make persistence easy to verify. Uploads through Logic Apps simplify coordination but limit clip size. For longer lessons I would use scoped direct uploads and verify them before publishing. DeepSeek and OpenAI Codex assisted with implementation, testing, sample media and this walkthrough.”

## Query for the recording

Replace the example number with the ID just returned by Create. Keep the same query visible before and after deletion.

```sql
DECLARE @id int = 6;
SELECT id, title, difficulty, status, score_access, video_access,
       score_blob_path, video_blob_path, score_bytes, video_bytes
FROM dbo.scores WHERE id = @id;
```

The stored run report provides an independent check of the two downloaded files. The follow-up 404s concern the active endpoints. Do not claim physical erasure of Azure backups, user-specific identity, unlimited upload size or per-version history.
