"""Initialize an isolated loopback-only PostgreSQL cluster under .local/."""

import argparse
import secrets
import socket
import subprocess
from pathlib import Path

import psycopg
from psycopg import sql

LOCAL = Path(".local")
BIN = LOCAL / "postgresql" / "pgsql" / "bin"
DATA = LOCAL / "pgdata_secure"
LOG = LOCAL / "postgres.log"
ENV = Path(".env")
ADMIN_SECRET = LOCAL / "postgres_admin_password"


def command(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def available_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def setup(finish_port=None):
    if ENV.exists():
        raise RuntimeError("Existing .env found; preserve it and inspect before setup")
    initdb, pg_ctl = BIN / "initdb.exe", BIN / "pg_ctl.exe"
    if not initdb.is_file() or not pg_ctl.is_file():
        raise RuntimeError("Verified PostgreSQL binaries are not extracted in .local/postgresql/pgsql/bin")
    if finish_port is not None and not DATA.exists():
        raise RuntimeError("No project cluster exists to finish")
    if finish_port is None and DATA.exists():
        raise RuntimeError("Existing project cluster found; inspect it before setup")
    port = finish_port if finish_port is not None else available_port()
    admin_password = ADMIN_SECRET.read_text(encoding="utf-8").strip() if finish_port is not None else secrets.token_urlsafe(36)
    project_password = secrets.token_urlsafe(36)
    if finish_port is None:
        ADMIN_SECRET.write_text(admin_password + "\n", encoding="utf-8")
        command(str(initdb), "-D", str(DATA.resolve()), "-U", "postgres", "--pwfile", str(ADMIN_SECRET.resolve()),
                "--auth-host=scram-sha-256", "--auth-local=scram-sha-256", "--encoding=UTF8", "--no-instructions")
        command(str(pg_ctl), "-D", str(DATA.resolve()), "-l", str(LOG.resolve()), "-o", f"-h 127.0.0.1 -p {port}", "-w", "start")
    try:
        with psycopg.connect(host="127.0.0.1", port=port, dbname="postgres", user="postgres", password=admin_password, connect_timeout=10, autocommit=True) as conn:
            if conn.execute("SELECT 1 FROM pg_roles WHERE rolname = 'retail_revenue'").fetchone():
                conn.execute(sql.SQL("ALTER ROLE retail_revenue LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {}").format(sql.Literal(project_password)))
            else:
                conn.execute(sql.SQL("CREATE ROLE retail_revenue LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {}").format(sql.Literal(project_password)))
            if not conn.execute("SELECT 1 FROM pg_database WHERE datname = 'retail_revenue'").fetchone():
                conn.execute("CREATE DATABASE retail_revenue OWNER retail_revenue")
        ENV.write_text(
            f"POSTGRES_HOST=127.0.0.1\nPOSTGRES_PORT={port}\nPOSTGRES_DB=retail_revenue\n"
            f"POSTGRES_USER=retail_revenue\nPOSTGRES_PASSWORD={project_password}\n", encoding="utf-8")
        with psycopg.connect(host="127.0.0.1", port=port, dbname="retail_revenue", user="retail_revenue", password=project_password, connect_timeout=10) as conn:
            result = conn.execute("SELECT current_user, inet_server_addr()").fetchone()
            if result[0] != "retail_revenue" or str(result[1]) != "127.0.0.1":
                raise RuntimeError("Project login or loopback binding check failed")
        print(f"Project PostgreSQL ready on 127.0.0.1:{port}; project login verified")
    except Exception:
        # Keep the cluster for inspection; never remove or replace it automatically.
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--finish-port", type=int, help="Finish an already initialized project cluster after an interrupted setup")
    setup(parser.parse_args().finish_port)
