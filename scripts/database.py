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


TABLES = ("scores", "classroom")


def read_table(cur, table, lock=False):
    assert table in TABLES
    hint = " WITH (TABLOCKX, HOLDLOCK)" if lock else ""
    cur.execute(f"SELECT * FROM dbo.{table}{hint} ORDER BY id")
    return json.loads(json.dumps(cur.fetchall(), default=lambda v: v.isoformat()))


def snapshot():
    with connect() as conn, conn.cursor() as cur:
        data = {table: read_table(cur, table, True) for table in TABLES}
        conn.commit()
        return data


def rows():
    with connect() as conn, conn.cursor() as cur:
        return read_table(cur, "scores")


def validate(data):
    if set(data) != set(TABLES):
        raise ValueError("Both tables are required")
    for records in data.values():
        if not isinstance(records, list) or len({r["id"] for r in records}) != len(records):
            raise ValueError("Invalid or duplicate identity")
    users = {r["id"] for r in data["classroom"] if r["kind"] == "user"}
    for row in data["scores"]:
        if row.get("owner_id") is not None and row["owner_id"] not in users:
            raise ValueError("Missing owner")
    for row in data["classroom"]:
        if row["kind"] == "submission" and row.get("status") in ("submitted", "reviewed") and not row.get("blob_path"):
            raise ValueError("Unpublished submission in backup")


def restore(path=None):
    latest = LOCAL / "latest.json"
    source = Path(path) if path else (latest if latest.is_file() else ORIGINAL)
    data = json.loads(source.read_text())
    legacy = isinstance(data, list)
    if legacy:
        data = {"scores": data, "classroom": []}
    validate(data)
    with connect() as conn, conn.cursor() as cur:
        existing = {t: read_table(cur, t, True) for t in TABLES}
        if any(existing.values()):
            print("Existing database preserved. No restore performed.")
            return
        for table in reversed(TABLES):
            cur.execute(f"SELECT name FROM sys.columns WHERE object_id = OBJECT_ID('dbo.{table}')")
            allowed = {row["name"] for row in cur.fetchall()}
            cur.execute(f"SET IDENTITY_INSERT dbo.{table} ON")
            for row in data[table]:
                if not set(row) <= allowed:
                    raise ValueError("Invalid backup columns")
                if table == "scores" and row.get("difficulty") == 0:
                    row["difficulty"] = None
                cols = ", ".join(f"[{c}]" for c in row)
                params = ", ".join(["%s"] * len(row))
                cur.execute(f"INSERT INTO dbo.{table} ({cols}) VALUES ({params})", tuple(row.values()))
            cur.execute(f"SET IDENTITY_INSERT dbo.{table} OFF")
            actual = read_table(cur, table)
            expected = sorted(data[table], key=lambda r: r["id"])
            if len(actual) != len(expected) or any(any(a[k] != v for k,v in e.items()) for a,e in zip(actual,expected)):
                raise RuntimeError("Restore verification failed for " + table)
        conn.commit()
        print("Verified restore:", {k:len(v) for k,v in data.items()})


def backup():
    records = snapshot()
    validate(records)
    if not records["scores"] or any(r["status"] != "READY" for r in records["scores"]):
        raise ValueError("Unexpected empty library or unfinished writes. Review before pausing.")
    LOCAL.mkdir(mode=0o700, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
    out = LOCAL / ("studio-" + stamp + ".json")
    with out.open("x") as f:
        out.chmod(0o600)
        json.dump(records, f, ensure_ascii=False, indent=2)
    if json.loads(out.read_text()) != snapshot():
        raise RuntimeError("Backup verification failed")
    tmp = LOCAL / (stamp + ".tmp")
    tmp.write_bytes(out.read_bytes())
    tmp.chmod(0o600)
    tmp.replace(LOCAL / "latest.json")
    print("Verified SQL snapshot", out.name, {k:len(v) for k,v in records.items()})
    return out


if __name__ == "__main__":
    backup()
