# BookRent API

[![CI](https://github.com/gettymi/BookRentAPI/actions/workflows/ci.yml/badge.svg)](https://github.com/gettymi/BookRentAPI/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11-3776AB?logo=python&logoColor=white)
![Coverage](https://img.shields.io/badge/coverage-91%25-brightgreen)

An asynchronous REST API for a book-rental service: a catalog, user accounts,
and rentals with real business rules. FastAPI, PostgreSQL and Redis, with the
test suite running against real databases on every push.

## What it does

- **Catalog** with filtering by title, author, year and price range, and
  pagination. Admins add, edit and delete books; everyone can browse.
- **Accounts and auth.** Registration, login, short-lived access tokens and
  long-lived refresh tokens (`POST /auth/refresh`). Admin-only endpoints are
  guarded by a dependency, not by checks scattered through handlers.
- **Rentals** with rules enforced in one place: 1 to 90 days, at most 3 active
  rentals per user, no new rental while one is overdue, tiered pricing, and a
  damage flag on return. Admins can list every overdue rental.
- **Operations:** `/health` checks the database connection, `/metrics` reports
  user, book and active-rental counts, and every log line goes to stdout in
  one format.

## Stack

| | |
|---|---|
| API | FastAPI, Pydantic v2, pydantic-settings |
| Database | PostgreSQL 16, SQLAlchemy 2.0 (async) with asyncpg, Alembic |
| Cache | Redis 7 (`redis.asyncio`) |
| Auth | JWT (python-jose), bcrypt |
| Tests | pytest, pytest-asyncio, HTTPX, pytest-cov |
| Delivery | Docker Compose, GitHub Actions |

## Decisions worth explaining

**Three layers, one direction.** Routers handle HTTP, services hold the
business rules, repositories talk to the database. A rule such as "no new
rental while one is overdue" lives in `RentalService` only, so it holds for
every caller, not just one endpoint.

**Two users cannot rent the same copy.** Renting reads the book with
`SELECT … FOR UPDATE`. A second request for the same copy waits for the
first transaction to finish and then sees it as unavailable, instead of both
requests passing the availability check at the same moment.

**Refresh tokens cannot open the API.** Every token carries a `type` claim.
Protected endpoints accept only `access`; `/auth/refresh` accepts only
`refresh`. Without this, a 7-day refresh token would work as a 7-day access
token.

**Cache-aside for the catalog.** Catalog pages are cached in Redis for 60
seconds. Any change that affects them (a book added, edited or deleted, a
copy rented or returned) drops every cached page. The keys are found with
`SCAN`, not `KEYS`: `KEYS` walks the whole keyspace in one blocking call and
stalls every other Redis client while it runs.

**Tests hit real databases.** Each test gets a freshly created schema in a
real PostgreSQL database, and the suite talks to the app through HTTPX like
a client would. No mocked database, so SQL and transaction behaviour are
tested too.

**Coverage that counts async code.** SQLAlchemy's async layer runs on
greenlets, which hide code after an `await` from coverage by default.
`pyproject.toml` sets `concurrency = ["greenlet", "thread"]`; without it the same suite
reports about 74% instead of 91%.

## Running it

```bash
cp .env.example .env                       # defaults match docker-compose
docker compose up -d --build
docker compose exec api alembic upgrade head
```

- API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs

A Postman collection is in `postman/bookrent_collection.json`. Its login
request stores the token and applies it to every protected request.

## Tests and CI

```bash
docker compose exec api pytest --cov=app --cov-report=term-missing
```

GitHub Actions runs the same suite on every push and pull request, with
PostgreSQL 16 and Redis 7 as service containers, and publishes the coverage
report to the job summary.

![Test coverage report](assets/coverage-report.png)

## Environment

| Variable | Purpose |
|---|---|
| `ENVIRONMENT` | `dev`, `staging` or `prod` |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASS`, `DB_NAME` | PostgreSQL connection |
| `REDIS_URL` | Redis connection |
| `SECRET_KEY` | JWT signing key (`openssl rand -hex 32`) |
| `ALGORITHM` | JWT algorithm, `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access token lifetime, default 30 |
| `REFRESH_TOKEN_EXPIRE_MINUTES` | Refresh token lifetime, default 10080 (7 days) |

## Layout

```
app/
  routers/        HTTP layer: books, users, auth, rentals
  services/       business rules
  repositories/   database access
  models/         SQLAlchemy models
  schemas/        Pydantic request and response models
  core/           config, database, Redis, security, dependencies
migrations/       Alembic
tests/            pytest suite, real PostgreSQL and Redis
postman/          Postman collection
```

## Not done yet

- Refresh tokens are not revoked on logout; a stolen refresh token stays
  valid until it expires. A deny-list in Redis would close that.
- Catalog invalidation drops every cached page on any change. Fine at this
  size; a busy catalog would want per-key or versioned invalidation.
