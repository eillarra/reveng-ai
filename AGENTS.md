# Agent guidance for reveng-ai

This file is the canonical source of truth for AI coding agents working in this repo.
Aliases: `CLAUDE.md` and `.github/copilot-instructions.md` are symlinks to this file.

## Core philosophy

- **Proactive collaboration**: do not blindly follow instructions. If a request is ambiguous, overly complex, or risky, challenge it and suggest a better alternative.
- **Maintainability first**: prioritise code that is easy to read, understand, and modify.
- **Simplicity (KISS & YAGNI)**: favour the most straightforward solution. Do not add functionality that has not been explicitly requested.
- **Consistency over novelty**: follow existing codebase conventions. Only introduce new patterns when clearly justified.

## Code generation style

- **Self-documenting code**: clear, unabbreviated names. Decompose into single-purpose functions. Use type hints.
- **Strategic commenting**: avoid comments explaining _what_ code does. Only comment _why_ when not obvious.
- **Testability**: write code that is easy to test. Prefer pure functions and clear interfaces.

## Stack

- **Backend**: Django 6.0 (native Class-Based Views, no DRF), Python 3.14, managed with uv. Server-rendered site — no HTTP JSON API.
- **Background jobs**: Huey (Redis-backed), tasks in `reveng_ai/tasks/`.
- **DB**: MySQL in production (`mysqlclient`), SQLite in-memory in tests.
- **Storage**: S3 via django-storages + boto3.
- **Auth**: django-allauth (Microsoft / UGent OAuth2).
- **Admin**: Unfold.
- **Observability**: Sentry SDK (Django integration).

## Commands

A `./run` wrapper exists. **All project commands must be prefixed with `./run`** — it loads `.env` and invokes `uv run`. Do not call `uv` / `pytest` / `python manage.py` directly.

## Commit conventions

Conventional Commits. Short form: `feat: ...`, `fix: ...`, `docs: ...`, `refactor: ...`, `test: ...`, `chore: ...`, `perf: ...`. No attribution trailers.
Optional scope: `type(scope): description` (e.g. `fix(events): handle missing registration id`).
Imperative mood, lowercase, no trailing period.
Breaking change: `feat!: ...` or a `BREAKING CHANGE:` footer.
Never use vague messages like `wip` or `update`.

## Git workflow

- Always branch from `main`. Never branch from another feature branch.
- Branch naming: `type/short-description` in kebab-case (`feat/results-import`, `fix/ranking-tiebreak`, `chore/update-deps`).
- Open a PR as soon as the branch has meaningful work — draft PRs are fine.
- The PR title becomes the squash-merge commit, so write it as a conventional commit.
- One PR per logical change — do not bundle unrelated fixes.

## Testing

Testing conventions are in the Python section below. Django-specific patterns (settings module, markers) are in the Django section.

## Error monitoring (Sentry)

You have access to the Sentry MCP server. Use it to investigate errors proactively when debugging issues.

- **`regionUrl`**: `https://de.sentry.io`
- **`organizationSlug`**: `ea06`
- **`projectSlugOrId`**: `reveng-ai` (backend service)

When resolving issues, prefer **`resolvedInNextRelease`** over `resolved` — this signals the fix is in the next deployment rather than already live.

### Bug fix workflow

When a Sentry issue reveals a bug that isn't covered by an existing test, always add a regression test before (or alongside) the fix:

1. **Reproduce first**: write a test that fails against the current code, confirming you've isolated the root cause.
2. **Fix the code**: make the test pass.
3. **Verify no new gaps**: confirm no related paths are left uncovered.

Never close a Sentry bug without a corresponding regression test. The fix lives in the code; the test ensures it stays fixed.

---

# Python

## General

- All code must be PEP 8 compliant.
- All function signatures must use type hints.

## Docstring format (reStructuredText)

- All public functions, methods, and modules **must** have a docstring.
- Format must be reStructuredText (reST) to be compatible with Sphinx.
- Provide clear descriptions for parameters, return values, and any exceptions raised.
- Do not include type information — it is already in the function signature.
- All `:param`, `:returns`, and `:raises` descriptions must end with a period (`.`) for consistency.

```python
def get_user_by_id(user_id: int, is_active: bool = True) -> User | None:
    """Fetch a user from the database by their primary key.

    :param user_id: The primary key of the user to retrieve.
    :param is_active: If True, only search for active users.
    :returns: The User object or None if not found.
    :raises User.DoesNotExist: If no user with the given ID is found.
    """
    # ... function implementation ...
```

## Commands

```
./run pytest --cov=reveng_ai --cov-report=term      # full test suite with coverage
./run ruff format .                                   # format
./run ruff check reveng_ai                             # lint (must be clean before commit)
```

Framework-specific commands (dev server, migrations, huey) are in the Django section below.

## Testing (pytest)

We test **behaviour**, not functions. We test **boundaries**, not external libraries.

- All new code requires tests.
- Tests live in `tests/`, never inline next to source (no `tests.py` inside package modules).
- Structure tests using the Arrange-Act-Assert (AAA) pattern.
- Use `@pytest.fixture` for setup and `@pytest.mark.parametrize` for testing multiple inputs.
- Fixtures and factories: `tests/_factories/` (factory-boy), `tests/conftest.py`. Reuse them; do not redefine model factories per test.
- Anything touching the filesystem or external services must be guarded/mocked. Never hit the production DB or live APIs in tests.
- Coverage config lives in `pyproject.toml` (`[tool.coverage.*]`); `--cov=reveng_ai` is already in `addopts`.

### Test-review workflow

When asked to review, audit, or add tests to existing code, apply this sequence:

1. **Read the tests first.** Critically evaluate each test: does the assertion actually verify the claimed behaviour, or is it trivially true? Are edge cases and failure paths covered? Are there implicit assumptions that could make the test fragile?
2. **Adjust the tests** to fix any identified weaknesses before running them.
3. **Run the adjusted suite.** A failing test after adjustment is valuable — it reveals a real bug in production code.
4. **Fix the production code** to make failing tests pass — never weaken a test to force it green.

## Ruff

- Ruff handles both linting and formatting. Config lives in `pyproject.toml`.
- Selected rule sets: `E`, `F`, `UP`, `B`, `SIM`, `I`, `DJ`. `target-version = "py314"`, `line-length = 120`. `SIM105` is ignored.
- Excludes: `.venv`, `reveng_ai/migrations`. Do not inline-ignore without a justification comment.
- Run `ruff format . && ruff check reveng_ai` (via `./run`) before committing. CI enforces a clean tree.

---

# Django

## General

- Follow the "Fat Models, Thin Views" principle. Business logic belongs in models or managers; views stay thin. Cross-cutting logic (email, Excel, S3, reports) lives in `reveng_ai/services/` — use it, do not duplicate it in views.
- Prefer Class-Based Views over function-based views. The base view class is `WebView` (`reveng_ai/site/views/base.py`), subclassing `django_for_agents.views.ViewForAgents` with JSON-LD schema and content management hooks.
- Use the ORM efficiently. Prevent N+1 with `select_related` (FK / one-to-one) and `prefetch_related` (M2M / reverse). Prefer `values()` / `values_list()` when you only need a few columns.
- Avoid raw SQL unless the ORM genuinely cannot express the query efficiently — and even then, prefer `Manager.raw()` or parameterised queries over string-interpolated SQL.

## Migrations

- Never edit a shipped migration. Always `makemigrations reveng_ai` to create a new one.
- Data migrations go in their own migration file; keep them reversible where possible.
- Note: tests run with migrations disabled (`MIGRATION_MODULES = DisableMigrations()` in `reveng_ai/settings/test.py`), so schema changes are picked up from model definitions directly.

## Commands (Django-specific)

```
./run server                                        # Django dev server
./run huey                                          # huey worker
./run python manage.py makemigrations reveng_ai     # new migration
./run python manage.py migrate                      # apply migrations
```

## Testing (Django-specific patterns)

- Backend settings module: `DJANGO_SETTINGS_MODULE = "reveng_ai.settings.test"` (set in `pyproject.toml`). Tests use SQLite in-memory and migrations are disabled for speed.
- Marker: `@pytest.mark.django_db` for anything touching the database. No custom markers are registered.
- Test files are flat in `tests/` (e.g. `test_events.py`, `test_registration.py`); factories live in `tests/_factories/` and are re-exported from `tests/conftest.py`.
- Use `django.test.Client` for view tests; `RequestFactory` when you need a request object without a full response cycle.
- Test class naming: `TestPlaceModel`, `TestRegistrationFlow` — describe the behaviour under test.
