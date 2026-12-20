# Recording sessions on the configured Mac

The web files, workflows, older placeholder media and release packages persist. When paused, the Function App is stopped and the temporary Basic database has been removed. The public page cannot load the library until both resources are available.

## Start

From the repository root, with the existing Azure for Students session, run

```bash
CW2_TEMP_SQL_RULE=1 ./scripts/resume_after_pause.sh
```

This starts a billed Basic SQL session if needed, records its database ID, creates the table only if absent, restores the newest verified local backup into an empty table, starts the Function App, refreshes the SQL connector and checks the website API. The original December 14 JSON is the fallback. A historical difficulty of zero is restored as an unspecified level. The original file stays intact. The flag allows a temporary single-address firewall rule only if the Azure SQL connection reports that address as blocked. The helper removes its own rule in a finally block.

The existing SQL credentials are in the ignored local environment file. The three demo accounts live only in the local `../CW2_演示账号.txt`; the site does not display them. The older studio key in `.local/teacher.key` is still accepted by the scores API but no longer asked for on screen. Keep credentials and every signed URL off screen.

The library includes CC BY 4.0 arrangements and public-domain keyboard editions. See README and the credits attached to each score.

## Check and stop

```bash
.venv/bin/python scripts/live_check.py
CW2_TEMP_SQL_RULE=1 ./scripts/pause_after_recording.sh --backup-and-remove-session-db
```

The stop command checks database identity, stops Functions, takes two matching SQL snapshots of dbo.scores and dbo.classroom, saves an owner-only local backup and removes only the session database. Keep the private library container and the ignored .local directory. Restore both tables with their original identities before serving traffic.

The dated JSON and `.local/latest.json` are private local restore files. The SQL client environment requires Python 3.11, python-tds, pyOpenSSL and certifi. The admin environment requires Azure CLI with Azure DevOps, azure-storage-blob and requests.
