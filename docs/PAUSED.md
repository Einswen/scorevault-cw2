# Recording sessions on the configured Mac

The web files, workflows, older placeholder media and release packages persist. When paused, the Function App is stopped and the temporary Basic database has been removed. The public page cannot load the library until both resources are available.

## Start

From the repository root, with the existing Azure for Students session, run

```bash
CW2_TEMP_SQL_RULE=1 ./scripts/resume_after_pause.sh
```

This starts a billed Basic SQL session if needed, records its database ID, creates the table only if absent, restores the newest verified local backup into an empty table, starts the Function App, refreshes the SQL connector and checks the website API. The original December 14 JSON is the fallback. A historical difficulty of zero is restored as an unspecified level. The original file stays intact. The flag allows a temporary single-address firewall rule only if the Azure SQL connection reports that address as blocked. The helper removes its own rule in a finally block.

The existing SQL credentials are in the ignored local environment file. The teacher key is in `.local/teacher.key` with owner-only permissions. Paste it into **Teacher sign in** before showing any private files. Keep the key and every signed URL off screen. A browser reload clears the in-memory teacher session.

Use the two files in `demo/`. The historical Moonlight record contains test placeholders, which are deliberately unavailable for playback. The two original container read links appeared in an earlier revision and were dated to expire on 1 February 2027. No new media goes into those containers. Do not reuse old links. The current workflow trigger is named library and all signed callbacks are resolved on the server.

## Check and stop

```bash
.venv/bin/python scripts/live_check.py
CW2_TEMP_SQL_RULE=1 ./scripts/pause_after_recording.sh --backup-and-remove-session-db
```

The explicit stop command checks the unique database ID, stops the Function App, reads every score twice, compares the backup against the second read, then removes only the database created by the start command. It retains SQL Server, both original containers and the new private library. If validation fails, the database remains billed. Inspect the error and finish the backup before retrying. A SQL metadata backup does not contain the file bytes.

The dated JSON and `.local/latest.json` are private local restore files. The SQL client environment requires Python 3.11, python-tds, pyOpenSSL and certifi. The admin environment requires Azure CLI with Azure DevOps, azure-storage-blob and requests.
