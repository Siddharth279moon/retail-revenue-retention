# Local PostgreSQL setup on Windows

This machine has a dedicated, project-local PostgreSQL 18.7 instance under ignored `.local/`. It was obtained as an [EDB binary archive linked by PostgreSQL](https://www.postgresql.org/download/windows/), verified against EDB's published SHA-256, and initialized with password authentication. Its active cluster is `.local/pgdata_secure` and binds to loopback; the chosen port is recorded only in the local `.env`. A non-superuser `retail_revenue` login owns the `retail_revenue` database. The first interrupted setup left a stopped cluster in `.local/pgdata`; it is not the active database. A new checkout may use any PostgreSQL installation location and available local port.

For a fresh Windows installation, the same official page also offers an installer with the PostgreSQL server and command-line tools (`psql`, `createdb`, and related utilities). pgAdmin and StackBuilder are optional for this project. Use a local port that is available on the target machine.

With a standard installation, open a new PowerShell session and check:

```powershell
psql --version
createdb --version
Get-Service *postgres*
```

If the commands are not on PATH, use the executables in the installed PostgreSQL `bin` directory. The service check shows whether a local server was registered; it does not prove that the project database exists.

For a separate standard installation, connect locally as the administrative `postgres` role, then create a project login without superuser or role-creation rights. Inside `psql`:

```sql
CREATE ROLE retail_revenue LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
\password retail_revenue
CREATE DATABASE retail_revenue OWNER retail_revenue;
```

The interactive [`\password` command](https://www.postgresql.org/docs/current/app-psql.html) avoids putting a cleartext password in a command or SQL history. PostgreSQL documents [role attributes](https://www.postgresql.org/docs/current/role-attributes.html) and [`CREATE DATABASE`](https://www.postgresql.org/docs/current/sql-createdatabase.html). Then test the project login with `psql -h localhost -U retail_revenue -d retail_revenue`; let it prompt for the password.

The project-local setup generated `.env` with `POSTGRES_HOST=127.0.0.1`, its chosen `POSTGRES_PORT`, `POSTGRES_DB=retail_revenue`, `POSTGRES_USER=retail_revenue`, and a generated password. Do not print or commit it. `.env.example` contains placeholders. The raw loader uses these values; see [raw loading](raw_loading.md).
