import os
import re
import sys

import certifi
import pytds

env = {}
for line in open(".env"):
    line = line.strip()
    if "=" in line:
        k, v = line.split("=", 1)
        env[k] = v

server = f"{env['SQL_SERVER']}.database.windows.net"
db = env["SQL_DB"]
user = env["SQL_ADMIN"]
pwd = env["SQL_PASSWORD"]

sql = open("sql/schema.sql").read()
batches = [b.strip() for b in re.split(r"^\s*GO\s*$", sql, flags=re.M | re.I) if b.strip()]

conn = None
for attempt_user in (user, f"{user}@{env['SQL_SERVER']}"):
    try:
        conn = pytds.connect(
            server=server, database=db, user=attempt_user, password=pwd,
            port=1433, cafile=certifi.where(), login_timeout=60, timeout=120,
        )
        print("connected as", attempt_user)
        break
    except Exception as exc:  # noqa: BLE001
        print("connect failed with", attempt_user, "->", exc)

if conn is None:
    sys.exit(1)

with conn.cursor() as cur:
    for batch in batches:
        print("exec:", batch[:70].replace("\n", " "))
        cur.execute(batch)
conn.commit()
conn.close()
print("schema applied OK")
