# ScriptDeck

A backend for content creators to manage their scripts through a production lifecycle — from idea to published. Use it from the terminal (CLI) or over HTTP (REST API).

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
| GET | `/` | Health check |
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

Every route except `/`, `/auth/register` and `/auth/token` needs `Authorization: Bearer <token>`, and returns 401 if the token is missing, invalid or expired.

Business rules:

- Every new script starts in `idea`: the create body has no `status`.
- `PUT` replaces a script's content but keeps its `status`.
- Status changes go through `PATCH`, one step at a time; any other move returns 409.
- Emails are stored in lowercase, so `Orne@Example.com` and `orne@example.com` are the same account.
- Passwords must be 15 to 128 characters long, following NIST SP 800-63B for password-only logins.
- Passwords are never stored: only their Argon2id hash, with a random salt per user. Responses never include the password or its hash.
- Login errors are generic: a wrong password and an unknown email get the same 401 (`Incorrect email or password`). When the email doesn't exist, the server still checks a dummy Argon2 hash, so the response time doesn't reveal which emails are registered either.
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
│   ├── test_models.py          # The script state machine (unit tests, no database)
│   └── test_scripts.py         # Scripts: status changes, filters, replace and delete
├── tools/
│   └── migrate_sqlite_to_postgres.py  # One-off copy of the old SQLite data into PostgreSQL
├── alembic.ini                 # Alembic configuration (no database URL: it comes from .env)
├── .env.example                # Template for your local .env (copy it and fill it in)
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

32 tests and 71% coverage: the script state machine, registration and login, roles, data ownership, soft delete and the script endpoints. Not covered yet: the CLI, which opens its own session instead of using `get_db`, and the seed script.

## Project status

Working CLI and REST API over PostgreSQL, with the schema versioned by Alembic migrations: full CRUD for scripts from both the CLI and the API, filtered listing, aggregate statistics, foreign keys with `ON DELETE CASCADE`, and indexes on `status` and `creator_id`. The data from the original SQLite version was copied with a one-off script and checked row by row. The API validates requests and responses with Pydantic schemas and returns proper status codes (201, 204, 401, 403, 404, 409, 422), and status changes follow the script state machine. Type hints across every function and zero Ruff warnings. The API is organized in routers (one per resource). The API and the CLI share a service layer for script operations, and both talk to the database through the SQLAlchemy ORM. Configuration (the database URL and the key that signs tokens) is read from environment variables and a local `.env` file with pydantic-settings. Users can register: emails are unique and stored in lowercase, and passwords are stored only as Argon2id hashes. They can log in to get a signed JWT access token that expires after 30 minutes, and every route that touches data checks it through a FastAPI dependency. Every user has a role (`creator` or `agency_admin`): creators only see and change their own creators and scripts, admins see everything, and someone else's data looks exactly like data that doesn't exist. Deleting a creator is a soft delete: it gets a `deleted_at` timestamp, and one rule in the service layer hides it and its scripts from the API, the CLI and the statistics, so it can be restored. A pytest suite of 32 tests runs against a separate PostgreSQL database, with 71% coverage.

Built as a learning project while working through a backend engineering roadmap. Next steps: a public deployment.
