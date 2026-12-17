"""Small, transactional SQL utilities for the existing ScoreVault database."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import certifi
import pytds

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
ORIGINAL = ROOT / "sql/backup/scorevault-scores-20261214.json"


def connect():
    config = dict(s.split("=", 1) for s in (ROOT / ".env").read_text().splitlines()
                  if "=" in s and not s.startswith("#"))
    assert config['SQL_DB'] == 'scorevault' and config['SQL_SERVER'] == 'sql-scorevault-b01089110'
    return pytds.connect(server=config["SQL_SERVER"] + ".database.windows.net",
                         database=config["SQL_DB"], user=config["SQL_ADMIN"],
                         password=config["SQL_PASSWORD"], port=1433, cafile=certifi.where(),
                         login_timeout=25, timeout=60, as_dict=True)


def initialise():
    with connect() as conn, conn.cursor() as cur:
        for batch in re.split(r"^GO\s*$", (ROOT / 'sql/schema.sql').read_text(), flags=re.M | re.I):
            if batch.strip():
                cur.execute(batch)
        conn.commit()
    print("Verified dbo.scores schema.")


def restore(path=None):
    latest = LOCAL / "latest.json"
    source = Path(path) if path else (latest if latest.is_file() else ORIGINAL)
    rows = json.loads(source.read_text())
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT TOP 1 id FROM dbo.scores WITH (TABLOCKX, HOLDLOCK)")
        if cur.fetchone():
            print("Existing rows preserved. No restore needed.")
            return
        cur.execute("SELECT name FROM sys.columns WHERE object_id = OBJECT_ID('dbo.scores')")
        allowed = {row["name"] for row in cur.fetchall()}
        cur.execute("SET IDENTITY_INSERT dbo.scores ON")
        for row in rows:
            if not set(row) <= allowed or 'id' not in row:
                raise ValueError("Invalid backup columns")
            if row.get("difficulty") == 0:  # historical sentinel for an unknown level
                row["difficulty"] = None
            cols = ", ".join(f"[{c}]" for c in row)
            params = ", ".join(["%s"] * len(row))
            cur.execute(f"INSERT INTO dbo.scores ({cols}) VALUES ({params})", tuple(row.values()))
        cur.execute("SET IDENTITY_INSERT dbo.scores OFF")
        conn.commit()
        print(f"Restored {len(rows)} rows from {source.name}.")


def rows():
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM dbo.scores ORDER BY id")
        return json.loads(json.dumps(cur.fetchall(), default=lambda v: v.isoformat()))


def backup():
    records = rows()
    if not records or any(r['status'] != 'READY' for r in records):
        raise ValueError("Unexpected empty library or unfinished writes. Review before pausing.")
    LOCAL.mkdir(mode=0o700, exist_ok=True)
    out = LOCAL / ("scores-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f") + ".json")
    out.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n")
    if json.loads(out.read_text()) != rows():
        raise RuntimeError("Backup verification failed")
    tmp = LOCAL / 'latest.tmp'
    tmp.write_bytes(out.read_bytes())
    tmp.replace(LOCAL / "latest.json")
    print("Verified SQL data against", out.name, "rows:", len(records))
    return out


if __name__ == "__main__":
    backup()
