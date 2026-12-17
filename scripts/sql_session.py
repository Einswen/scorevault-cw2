"""Optional temporary /32 rule for the specific client address reported by Azure SQL."""
import logging
import ipaddress
import os
import re
import subprocess
import sys
from contextlib import contextmanager

from database import ROOT, connect, initialise, restore, backup, rows


@contextmanager
def client_session():
    # The driver may wrap a firewall message in a final timeout.
    class Denial(logging.Handler):
        address = None
        def emit(self, record):
            if record.exc_info:
                info = str(record.exc_info[1])
                match = re.search(r"Client with IP address '([0-9.]+)' is not allowed", info)
                if match:
                    self.address = match.group(1)

    handler = Denial()
    logger = logging.getLogger('pytds')
    level, propagate = logger.level, logger.propagate
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    try:
        try:
            conn = connect()
        finally:
            logger.removeHandler(handler)
            logger.setLevel(level)
            logger.propagate = propagate
    except Exception as error:
        reason = str(error.__cause__ or error)
        match = re.search(r"Client with IP address '([0-9.]+)' is not allowed", reason)
        if not (match or handler.address) or os.getenv("CW2_TEMP_SQL_RULE") != "1":
            print('SQL error:', type(error.__cause__ or error).__name__, re.sub(r'[0-9]+(?:\.[0-9]+){3}', '[IP]', reason)[:120])
            raise RuntimeError('Cannot connect to SQL. Check the current client IP rule or use CW2_TEMP_SQL_RULE=1.') from None
        address = ipaddress.IPv4Address(handler.address or match.group(1))
        if not address.is_global:
            raise RuntimeError('Not a public client address.')
    else:
        conn.close()
        yield
        return
    name = 'cw2-session-' + str(os.getpid())
    cmd = [str(ROOT/'.venv/bin/az'), 'sql', 'server', 'firewall-rule']
    args = ['-g','rg-scorevault-cw2','-s','sql-scorevault-b01089110','-n',name,'-o','none']
    print("Temporary single-client rule:",name,flush=True)
    try:
        subprocess.run(cmd + ['create'] + args + ['--start-ip-address',str(address),'--end-ip-address',str(address)],check=True)
        yield
    finally:
        subprocess.run(cmd + ['delete'] + args,check=True)
        print("Removed",name,flush=True)


if __name__ == '__main__':
    with client_session():
        if sys.argv[1] == 'restore':
            initialise()
            restore()
            print("Azure SQL rows:",len(rows()))
        elif sys.argv[1] == 'backup':
            backup()
        else:
            raise SystemExit('Expected restore or backup')
