"""Restore dbo.scores rows from the JSON logical backup (made before pausing SQL)."""
import json
import sys

import certifi
import pytds

env = {}
for line in open(".env"):
    line = line.strip()
    if "=" in line:
        k, v = line.split("=", 1)
        env[k] = v

path = sys.argv[1] if len(sys.argv) > 1 else "sql/backup/scorevault-scores-20261214.json"
rows = json.load(open(path))
if not rows:
    print("backup is empty")
    sys.exit(0)

conn = pytds.connect(
    server=f"{env['SQL_SERVER']}.database.windows.net",
    database=env["SQL_DB"],
    user=env["SQL_ADMIN"],
    password=env["SQL_PASSWORD"],
    port=1433,
    cafile=certifi.where(),
    login_timeout=60,
    timeout=120,
)
cur = conn.cursor()
cur.execute("DELETE FROM dbo.scores")
cols = list(rows[0].keys())
col_sql = ", ".join(f"[{c}]" for c in cols)
ph = ", ".join(["%s"] * len(cols))
cur.execute("SET IDENTITY_INSERT dbo.scores ON")
for r in rows:
    cur.execute(f"INSERT INTO dbo.scores ({col_sql}) VALUES ({ph})", [r[c] for c in cols])
cur.execute("SET IDENTITY_INSERT dbo.scores OFF")
conn.commit()
print("restored rows:", len(rows))
conn.close()
