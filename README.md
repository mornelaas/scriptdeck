# ScriptDeck

A backend for content creators to manage their scripts through a production lifecycle — from idea to published. Use it from the terminal (CLI) or over HTTP (REST API).

## Live demo

The API is live at **https://scriptdeck-w4e3.onrender.com**:

- Interactive docs: https://scriptdeck-w4e3.onrender.com/docs
- Health check: https://scriptdeck-w4e3.onrender.com/health

To try it, open the docs, click **Authorize** and log in with the demo account (the email goes in the `username` field). It's a `creator`, so it only sees its own creators and scripts:

- Email: `demo@example.com`
- Password: `demo-scriptdeck-2026`

It's a public demo, so please don't store real personal data in it. It runs on free plans: after 15 minutes without traffic the server sleeps, and the next request takes about a minute to wake it up. See [Deployment](#deployment).

## Tech Stack

- **Python 3.12+**
- **PostgreSQL 18** — relational database server
- **SQLAlchemy** — ORM that maps the tables to Python classes
- **psycopg 3** — PostgreSQL driver that SQLAlchemy uses under the hood
- **Alembic** — versioned database migrations generated from the models
- **FastAPI** — REST API framework built on type hints
- **Pydantic** — request and response validation with type hints
- **email-validator** — email format checks for Pydantic's `EmailStr`
- **pydantic-settings** — configuration from environment variables and `.env`
- **pwdlib + Argon2id** — password hashing
- **PyJWT** — signs and verifies the access tokens (JWT, HS256)
- **python-multipart** — lets FastAPI read the OAuth2 login form
- **Uvicorn** — ASGI server that runs the API
- **Typer** — CLI framework built on type hints
- **pytest + pytest-cov** — test suite and coverage report
- **httpx2** — HTTP client behind FastAPI's `TestClient` in the tests
- **Ruff** — linter + formatter
- **uv** — package and environment manager
- **Render** — hosts the API in production
- **Neon** — hosts the production PostgreSQL database

## The script lifecycle

A script moves through five states:

```
idea → borrador → listo → grabado → publicado
```

A script moves one step at a time, forward or back. `publicado` is final: once published, its status can't change.

## Installation

```bash
# 1. Clone the repository
git clone https://github.com/mornelaas/scriptdeck.git
cd scriptdeck

# 2. Create the virtual environment and install dependencies
uv sync

# 3. Activate it
source .venv/bin/activate   # On Windows: .venv\Scripts\activate

# 4. Create your local configuration from the template
cp .env.example .env
```

Then generate a secret key to sign the access tokens, and paste it as `SECRET_KEY` in your `.env`:

```bash
openssl rand -hex 32
```

The app refuses to start if `SECRET_KEY` is missing or shorter than 32 characters, and the real key never goes into Git: `.env` is ignored, and `.env.example` only has an empty placeholder. `ACCESS_TOKEN_EXPIRE_MINUTES` is optional (30 by default).

### Database

ScriptDeck needs a running PostgreSQL 18 server. On macOS, [Postgres.app](https://postgresapp.com/) is the easiest way to get one.

Create a role for the app and a database it owns. In `psql`, connected as your superuser:

```sql
CREATE ROLE scriptdeck_app WITH LOGIN;
\password scriptdeck_app
CREATE DATABASE scriptdeck OWNER scriptdeck_app;
```

Put that password in `DATABASE_URL` in your `.env` (letters and numbers only, so the URL stays valid). Then create the tables:

```bash
alembic upgrade head
```

The app connects with its own role instead of a superuser (least privilege): if its credentials ever leak, they only reach the `scriptdeck` database.

## Usage

### CLI

Once installed, the `scriptdeck` command is available in your terminal.

```bash
# List all scripts
scriptdeck list-all

# Filter by status, creator or platform
scriptdeck list-all --status borrador
scriptdeck list-all --creator-id 3
scriptdeck list-all --platform tiktok
scriptdeck list-all --status listo --creator-id 3

# Create a script in creator 3 (it always starts in idea)
scriptdeck add "How I started my startup" 3 --platform youtube

# Update a script's status
scriptdeck update 7 grabado

# Delete a script
scriptdeck delete 7

# Show statistics
scriptdeck stats

# Promote an existing user to agency_admin
scriptdeck promote-admin admin@example.com
```

Run `scriptdeck --help` to see all commands, or `scriptdeck <command> --help` for details on a specific one.

The CLI has full access: it sees and changes every creator's data, like an `agency_admin`, and needs no token. Anyone who can run it already has access to the server and the database. Like everyone else, it can't see [soft-deleted](#soft-delete) creators or their scripts.

### REST API

Start the development server:

```bash
uv run uvicorn scriptdeck.api:app --reload
```

The API runs at http://127.0.0.1:8000. Interactive docs:

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Welcome message |
| GET | `/health` | Liveness check for the hosting platform → 200 `{"status": "ok"}`, without touching the database |
| GET | `/scripts` | List the scripts you can see, optionally filtered by `status`, `creator_id` and `platform` |
| GET | `/scripts/{script_id}` | Get a single script (404 if it doesn't exist or isn't yours) |
| POST | `/scripts` | Create a script → 201 (422 if the body is invalid, or the creator doesn't exist or isn't yours) |
| PUT | `/scripts/{script_id}` | Replace a script's content → 200 (404 / 422) |
| PATCH | `/scripts/{script_id}` | Update only the fields sent → 200 (404 / 409 / 422) |
| DELETE | `/scripts/{script_id}` | Delete a script → 204 (404 if it doesn't exist or isn't yours) |
| GET | `/creators` | List the creators you can see, optionally filtered by `niche` |
| POST | `/creators` | Create a creator owned by you → 201 (422 if the body is invalid) |
| PATCH | `/creators/{creator_id}` | Update only the fields sent → 200 (404 / 422 if the handle doesn't start with @) |
| DELETE | `/creators/{creator_id}` | Soft delete a creator → 204: it and its scripts disappear from the API (404 if it doesn't exist, isn't yours or was already deleted) |
| GET | `/creators/{creator_id}/scripts` | List a creator's scripts (404 if the creator doesn't exist or isn't yours) |
| POST | `/auth/register` | Register a user, always as `creator` → 201 (409 if the email is already registered, 422 if the email is invalid or the password is shorter than 15 characters) |
| POST | `/auth/token` | Log in with the OAuth2 password form (`username` = email) → 200 with a bearer access token (401 if the email or password is wrong) |
| GET | `/users/me` | Get the logged-in user, including their `role` → 200 |
| GET | `/users` | List every user. Only for `agency_admin` → 200 (403 for a `creator`) |

Every route except `/`, `/health`, `/auth/register` and `/auth/token` needs `Authorization: Bearer <token>`, and returns 401 if the token is missing, invalid or expired.

Business rules:

- Every new script starts in `idea`: the create body has no `status`.
- `PUT` replaces a script's content but keeps its `status`.
- Status changes go through `PATCH`, one step at a time; any other move returns 409.
- Emails are stored in lowercase, so `Orne@Example.com` and `orne@example.com` are the same account.
- Passwords must be 15 to 128 characters long, following NIST SP 800-63B for password-only logins.
- Passwords are never stored: only their Argon2id hash, with a random salt per user. Responses never include the password or its hash.
- Login errors are generic: a wrong password and an unknown email get the same 401 (`Incorrect email or password`). When the email doesn't exist, the server still checks a dummy Argon2 hash, so the response time doesn't reveal which emails are registered either.
- Registration is the exception: `/auth/register` answers 409 when an email is already registered, so it does reveal which emails exist. It's an accepted trade-off that gives real users a clear error; rate limiting, planned for later, would slow down anyone trying to collect emails this way.
- Access tokens are JWTs signed with `SECRET_KEY` (HS256). They carry only the user id (`sub`) and an expiry (`exp`, 30 minutes by default), and the server doesn't store them.
- Every 401 includes `WWW-Authenticate: Bearer`, which tells the client how to authenticate.
- What each role can see and change is in [Roles and permissions](#roles-and-permissions).

Examples:

```bash
# Log in and keep the access token
token=$(curl -s -X POST http://127.0.0.1:8000/auth/token \
  -d "username=you@example.com" -d "password=a-long-enough-password" \
  | python -c "import json, sys; print(json.load(sys.stdin)['access_token'])")

# Call a protected route with it
curl http://127.0.0.1:8000/users/me -H "Authorization: Bearer $token"

# Create a script in one of your creators
curl -X POST http://127.0.0.1:8000/scripts \
  -H "Authorization: Bearer $token" \
  -H "Content-Type: application/json" \
  -d '{"title": "How I started my startup", "creator_id": 3, "platform": "youtube"}'
```

In Swagger UI, the **Authorize** button logs you in with your email and password, and the docs send the token with every request after that.

## Roles and permissions

Every user has a role: `creator`, the default for new accounts, or `agency_admin`.

| Action | `creator` | `agency_admin` | CLI |
|--------|-----------|----------------|-----|
| See scripts and creators | Only their own (others' → 404) | All | All |
| Create a creator | Owned by them | Owned by them | — |
| Edit a creator | Only their own (others' → 404) | Any | — |
| Delete a creator ([soft delete](#soft-delete)) | Only their own (others' → 404) | Any | — |
| Create, edit or move a script | Only into their own creators (others' → 422) | Into any creator | Into any creator |
| Delete a script | Only their own (others' → 404) | Any | Any |
| List every user (`GET /users`) | No (403) | Yes | — |
| Promote a user to `agency_admin` | No | No | `scriptdeck promote-admin` |

- Every creator has an owner (`creators.owner_id`), and every script belongs to a creator, so a script belongs to the owner of its creator.
- The role never comes from the request: `/auth/register` ignores a `role` in the body (no mass assignment, OWASP API3), and the only way to make an admin is the `promote-admin` CLI command, which needs access to the server.
- The role is read from the database on every request, not from the token: a demoted admin loses access right away, even with a token that hasn't expired.
- Someone else's script or creator gets the same 404 as one that doesn't exist, so nobody can find out which IDs exist (OWASP API1, broken object level authorization). Lists never fail: they only return what you can see, so they can be empty (200 with `[]`).
- A `creator_id` in the body follows the same idea: someone else's creator gets the same 422 `Creator not found` as one that doesn't exist.
- A soft-deleted creator follows it too, for every role: it and its scripts look exactly like data that doesn't exist.
- 403 is only for routes reserved to admins (function level, OWASP API5); 404 is for objects that aren't yours (object level).

## Soft delete

Deleting a creator doesn't remove its row: `DELETE /creators/{creator_id}` stamps `creators.deleted_at` with the current time (UTC), so a mistake can be undone.

- A deleted creator and its scripts disappear for everyone, admins and the CLI included: lookups by ID return 404 (the CLI prints "Script 65 not found" and exits with code 1), lists and `scriptdeck stats` leave them out, and a `creator_id` that points to it in a body gets 422.
- One rule decides what is visible: `_creator_visible_to(user)` in `services.py` builds the SQL condition (not deleted, plus the owner for a `creator`), and every query that reads creators or scripts applies it. Scripts have no `deleted_at` of their own: they are hidden through their creator.
- The rows stay in PostgreSQL, so `psql` still shows them. Filter with `deleted_at IS NULL` to see what the app sees.
- Restoring and purging (a real delete after a retention period) aren't built yet. Until then, a creator can be restored by hand: `UPDATE creators SET deleted_at = NULL WHERE id = 18;`

## Project structure

```
scriptdeck/
├── src/
│   └── scriptdeck/
│       ├── api.py              # FastAPI app entry point (includes the routers)
│       ├── config.py           # Settings read from environment variables and .env
│       ├── routers/            # API endpoints, one router per resource
│       │   ├── __init__.py     # Makes routers/ a Python package
│       │   ├── auth.py         # /auth endpoints (registration and login)
│       │   ├── creators.py     # /creators endpoints
│       │   ├── scripts.py      # /scripts endpoints
│       │   └── users.py        # /users endpoints (the logged-in user, and every user for admins)
│       ├── dependencies.py     # Shared FastAPI dependencies (SessionDep, ScriptDep, CreatorDep, CurrentUser, require_admin)
│       ├── services.py         # Service layer: script and creator rules, ownership, registration and login
│       ├── security.py         # Password hashing (Argon2id) and signed access tokens (JWT)
│       ├── orm/                # SQLAlchemy ORM: engine, sessions and models
│       │   ├── __init__.py     # Makes orm/ a Python package
│       │   ├── models.py       # Script, Creator and User models: the source of truth for the schema
│       │   └── session.py      # Engine, session factory and get_db
│       ├── cli.py              # CLI commands (Typer)
│       ├── models.py           # ScriptStatus and UserRole enums
│       ├── schemas.py          # Pydantic schemas (Create / Update / Out)
│       └── seed.py             # Fake data for development, written through the ORM
├── migrations/                 # Alembic migration environment
│   ├── env.py                  # Connects Alembic to DATABASE_URL and the ORM models
│   └── versions/               # One file per schema change, each with upgrade and downgrade
├── tests/                      # pytest suite (see Testing)
│   ├── conftest.py             # Fixtures: test database, rollback per test, TestClient and users
│   ├── test_auth.py            # Registration, login, /users/me and roles
│   ├── test_creators.py        # Ownership and soft delete of creators
│   ├── test_database.py        # The test database itself: connection and isolation
│   ├── test_docs.py            # OpenAPI docs: every route that can return 404 declares it
│   ├── test_health.py          # GET /health, the liveness check
│   ├── test_models.py          # The script state machine (unit tests, no database)
│   └── test_scripts.py         # Scripts: status changes, filters, replace and delete
├── tools/
│   └── migrate_sqlite_to_postgres.py  # One-off copy of the old SQLite data into PostgreSQL
├── alembic.ini                 # Alembic configuration (no database URL: it comes from .env)
├── .env.example                # Template for your local .env (copy it and fill it in)
├── .python-version             # Python version for uv and Render (3.14)
├── pyproject.toml              # Project metadata, dependencies and tooling config
├── uv.lock                     # Exact versions of every dependency
└── README.md
```

## Architecture

The API and the CLI are two entry points to the same service layer. The script operations live in `services.py`, and both call them instead of repeating the logic:

```
HTTP request → router ─┐
                       ├→ services.py → ORM session → PostgreSQL
CLI command  → cli.py ─┘
```

- `services.py` holds the script rules: the creator must exist and be visible to the user, and status changes follow the state machine.
- It raises domain errors (`CreatorNotFoundError`, `InvalidTransitionError`), and each entry point translates them: the API into HTTP status codes (422, 409), the CLI into a message and exit code 1.
- Registration follows the same pattern: `register_user` lowercases the email, raises `EmailAlreadyRegisteredError` if it is taken (the API returns 409), and stores only the password hash. Hashing lives in `security.py`, so the rest of the app never touches the hashing library.
- Login splits the work the same way: `authenticate_user` returns the user or `None`, and the router turns `None` into the generic 401 and creates the token with `create_access_token`.
- Protected routes declare `user: CurrentUser`. Before the route runs, the `get_current_user` dependency checks the request in three steps, and any failure stops it with a 401:

```
Authorization: Bearer <token>
  → OAuth2PasswordBearer   no header             → 401
  → decode_access_token    forged or expired     → 401
  → db.get(User, id)       user no longer exists → 401
  → the route receives the User
```

- `security.py` raises PyJWT's `InvalidTokenError` and knows nothing about HTTP: the dependency translates it into the 401, the same way the routers translate the service errors.
- The API gets its session from `SessionDep`, which opens one session per request (`get_db`) and always closes it. The CLI opens its own with `with SessionLocal() as db:`.
- `ScriptDep` and `CreatorDep` load the resource from the path if the user can see it, or stop the request with a 404 (`get_script_or_404`, `get_creator_or_404`).
- The visibility rule lives in one place: `_creator_visible_to(user)` in `services.py` returns the SQL condition a creator must meet for a user to see it: not soft deleted and, for a `creator`, owned by them. It uses `_owner_filter(user)`, which returns the `owner_id` a user is limited to, or `None` for full access (an `agency_admin`, or the CLI, which passes `user=None`). Lookups by ID (`get_script_for_user`, and `get_creator_for_user`, which also checks the `creator_id` in the body), lists (`list_scripts`, `list_creators`) and the statistics all apply it in the query; the queries on scripts join each script with its creator to do it.
- Admin-only routes add `dependencies=[Depends(require_admin)]`. It depends on `CurrentUser`, so it runs after the token check, and returns 403 if the user isn't an `agency_admin`.
- Listing, creating and soft deleting creators go through `services.py`; updating a creator still uses the ORM session directly from its router.
- Writes follow the session cycle: `add` → `commit` → `refresh`.
- The ORM models are the source of truth for the schema. Alembic turns every change into a versioned migration in `migrations/versions/`.
- `created_at`, `updated_at` and `deleted_at` are `timestamptz`: each one stores an exact instant, in UTC.
- `status` is a native PostgreSQL ENUM (`scriptstatus`), so `ORDER BY status` follows the lifecycle, from `idea` to `publicado`.
- `role` is a native PostgreSQL ENUM too (`userrole`), with `creator` as its server default.
- The API never deletes a creator's row: it soft deletes it (see [Soft delete](#soft-delete)). A real deletion would still take their scripts with it: `ON DELETE CASCADE` in the database, plus `cascade="all, delete"` and `passive_deletes=True` on the relationship, so the ORM leaves the cascade to PostgreSQL, ready for a future purge.
- `scripts.status`, `scripts.creator_id` and `creators.owner_id` are indexed, and every constraint follows a naming convention (`pk_scripts`, `fk_scripts_creator_id_creators`), so migrations can refer to them by name.
- `scripts.creator_id` and `creators.owner_id` are required (`NOT NULL`): every script has a creator, and every creator has an owner.
- `users.email` has a unique constraint (`uq_users_email`), backed by its own index: the database rejects a duplicate email even if two requests arrive at the same time.
- `created_at`, `updated_at` and `status` get their defaults from the database; SQLAlchemy refreshes `updated_at` on every ORM update.

## Development

```bash
# Lint and format: fix what can be fixed, format, then check again
uv run ruff check --fix .
uv run ruff format .
uv run ruff check .

# Run the test suite (see Testing)
uv run pytest

# Install pre-commit hooks (runs Ruff automatically before each commit)
pre-commit install

# Seed the database with fake data (the fake creators go to the first agency_admin, so promote one first; the fake scripts go only to those new creators)
python -m scriptdeck.seed
```

### Database migrations

```bash
# After changing the models: generate a migration, then review it line by line
alembic revision --autogenerate -m "describe the change"

# Apply every pending migration
alembic upgrade head

# Undo the last migration
alembic downgrade -1

# Show which revision the database is at
alembic current
```

Autogenerate writes a draft, so always review it before applying it. For example, adding a column with a new PostgreSQL ENUM doesn't create the type in `upgrade`, and `downgrade` never drops ENUM types: both need a manual `op.execute`.

A new `NOT NULL` column on a table that already has rows takes three steps in one migration: add it as nullable, fill it (backfill), then set `NOT NULL`. The `add_data_ownership` migration does this for `creators.owner_id`.

A new nullable column with no default takes a single step: the existing rows get `NULL`. The `add_deleted_at_to_creators` migration is an example, because `NULL` there means the creator isn't deleted.

## Testing

The test suite uses pytest and runs against its own PostgreSQL database, so it never touches your development data.

### One-time setup

```bash
# Create the test database, next to the development one
psql -d postgres -c "CREATE DATABASE scriptdeck_test OWNER scriptdeck_app;"
```

Then add `TEST_DATABASE_URL` to your `.env` (there is an example in `.env.example`). It is your `DATABASE_URL` with a database name that ends in `_test`.

### Running the tests

```bash
# Run the whole suite
uv run pytest

# Show each test by name
uv run pytest -v

# Measure coverage and list the lines that no test runs
uv run pytest --cov=scriptdeck --cov-report=term-missing
```

### How it works

- **Tables:** before the first test, the `engine` fixture in `tests/conftest.py` runs `alembic upgrade head` against the test database, so the tests use exactly the schema that the migrations build.
- **Isolation:** every test runs inside a transaction that is rolled back at the end (the `db` fixture). The services still call `commit()`, but it only closes a savepoint (`join_transaction_mode="create_savepoint"`), so nothing a test writes survives it and every test starts from an empty database.
- **The API:** the `client` fixture uses FastAPI's `TestClient` and overrides `get_db`, so every request in a test uses that test's session.
- **Users:** `ana_headers` and `beto_headers` (two creators) and `admin_headers` (an `agency_admin`) register a user and return a ready-to-use `Authorization` header.
- **Safety:** the tests refuse to run if `TEST_DATABASE_URL` is missing or its database name doesn't end in `_test`.

### What is covered

44 tests and 72% coverage: the script state machine, registration and login, roles, data ownership, soft delete, the script endpoints, the 404 responses declared in the OpenAPI docs and the health check. Not covered yet: the CLI, which opens its own session instead of using `get_db`, and the seed script.

## Deployment

ScriptDeck runs on two free managed services, both in the same region (Virginia, US East), so the queries between them travel a short distance:

- **[Render](https://render.com/)** runs the API as a web service, built from the `main` branch.
- **[Neon](https://neon.com/)** hosts PostgreSQL 18, the same major version as in development.

```
browser or curl → Render (HTTPS) → uvicorn → FastAPI → Neon (PostgreSQL)
```

### How a deploy works

Every push to `main` triggers a deploy (Render's auto-deploy, set to *On Commit*):

1. **Build:** `uv sync --locked --no-dev && uv cache prune --ci && uv run --no-sync alembic upgrade head`. It installs the exact versions in `uv.lock`, without the development tools, and then applies the pending migrations. The free plan has no pre-deploy step, so the migrations run at the end of the build: if one fails, the deploy stops and the previous version keeps running.
2. **Start:** `uv run --no-sync uvicorn scriptdeck.api:app --host 0.0.0.0 --port $PORT`. Render sends traffic to `0.0.0.0` on the port in `PORT`, and handles HTTPS before the request reaches uvicorn.
3. **Health check:** Render calls `GET /health` before it routes traffic to a new version, and every few seconds after that. `/health` doesn't touch the database, so these checks don't keep Neon awake.

### Configuration

There is no `.env` on the server: production reads its settings from environment variables set in Render.

- `DATABASE_URL`: Neon's direct connection, not the pooled one (SQLAlchemy already pools connections, and migrations are more reliable without PgBouncer in between), with the driver written out (`postgresql+psycopg://`) and TLS required (`sslmode=require`).
- `SECRET_KEY`: generated by Render, different from every local key, and stored nowhere else.
- The Python version comes from `.python-version` (3.14).

### Free-plan trade-offs

- **Cold starts:** Render stops the service after 15 minutes without traffic, and the next request takes about a minute to wake it up.
- **A sleeping database:** Neon suspends the database after 5 minutes without queries and closes its connections. `pool_pre_ping=True` makes SQLAlchemy test each pooled connection before it uses it and replace the dead ones, so the first request after a pause doesn't fail.
- **No shell on the server:** one-off tasks, like creating the first admin, run from a developer's machine.

### Creating the first admin

The API only creates `creator` accounts, so the first `agency_admin` is promoted with the CLI, pointed at the production database for one command only:

1. Register the account through the API (`POST /auth/register`).
2. Read the production `DATABASE_URL` into a shell variable, without showing it on screen or saving it in the shell history (zsh syntax):

   ```bash
   read -rs "PROD_DATABASE_URL?Paste the production DATABASE_URL: "
   ```

3. Run the command with that URL. An environment variable takes priority over `.env`, so only this command reaches production:

   ```bash
   DATABASE_URL="$PROD_DATABASE_URL" uv run scriptdeck promote-admin you@example.com
   ```

4. Delete the variable:

   ```bash
   unset PROD_DATABASE_URL
   ```

### Security checklist

- No secrets in the repository: Git ignores `.env`, and `.env.example` only has placeholders.
- The production `SECRET_KEY` is different from the local one.
- No real personal data: the production accounts use `example.com` addresses.

## Project status

Working CLI and REST API over PostgreSQL, with the schema versioned by Alembic migrations: full CRUD for scripts from both the CLI and the API, filtered listing, aggregate statistics, foreign keys with `ON DELETE CASCADE`, and indexes on `status` and `creator_id`. The data from the original SQLite version was copied with a one-off script and checked row by row. The API validates requests and responses with Pydantic schemas and returns proper status codes (201, 204, 401, 403, 404, 409, 422), and status changes follow the script state machine. Type hints across every function and zero Ruff warnings. The API is organized in routers (one per resource). The API and the CLI share a service layer for script operations, and both talk to the database through the SQLAlchemy ORM. Configuration (the database URL and the key that signs tokens) is read from environment variables and a local `.env` file with pydantic-settings. Users can register: emails are unique and stored in lowercase, and passwords are stored only as Argon2id hashes. They can log in to get a signed JWT access token that expires after 30 minutes, and every route that touches data checks it through a FastAPI dependency. Every user has a role (`creator` or `agency_admin`): creators only see and change their own creators and scripts, admins see everything, and someone else's data looks exactly like data that doesn't exist. Deleting a creator is a soft delete: it gets a `deleted_at` timestamp, and one rule in the service layer hides it and its scripts from the API, the CLI and the statistics, so it can be restored. A pytest suite of 44 tests runs against a separate PostgreSQL database, with 72% coverage. The API is deployed on Render, with its database on Neon: every push to `main` builds a new version, applies the pending migrations and checks its health before it goes live.

Built as a learning project while working through a backend engineering roadmap. Next steps: Docker containers, CORS for a future frontend, and rate limiting.
