# Agent guidance for reveng-ai

Canonical source of truth for AI coding agents in this repo. `CLAUDE.md` and `.github/copilot-instructions.md` are symlinks to this file.

## Core philosophy

- Challenge ambiguous, complex, or risky requests; suggest better alternative. Don't follow blindly.
- Maintainability first; KISS & YAGNI; consistency over novelty; self-documenting code, type hints everywhere, comments only for non-obvious _why_.

## Stack

- **Backend**: Django 6 (class-based views, no DRF), Python 3.15, uv. Server-rendered site — no JSON API.
- **Jobs**: huey (`reveng_ai/tasks/`), Redis-backed.
- **DB**: MySQL in production (`mysqlclient`), SQLite in-memory in tests.
- **Storage / Auth / Admin**: S3 via django-storages + boto3; django-allauth (Microsoft / UGent OAuth2); Unfold.
- **Observability**: Sentry SDK (Django integration).

## Commands

All project commands via `./run` (loads `.env`, invokes `uv run`). Never call `uv` / `pytest` / `python manage.py` directly.

## Commit conventions

Conventional Commits: `type(scope): description` — imperative, lowercase, no trailing period, one line, no attribution trailers. Types: `feat` / `fix` / `docs` / `refactor` / `test` / `chore` / `perf`. Breaking: `feat!:` / `BREAKING CHANGE:` footer. Never vague (`wip`, `update`).

## Git workflow

Branch + PR for sensitive areas — auth, permissions, serializers / schemas, payments, security settings, CI workflows — or when in doubt; everything else may go straight to `main`. Branch `type/short-description` from `main`; PR title (Conventional Commits) becomes the squash commit; one PR per logical change. Never merge your own PR.

## Specs

`openspec/specs/` is source of truth for behaviour; spec-driven changes via OpenSpec (`openspec/changes/`).

Bug findings live in `openspec/baseline.md` — one ledger; ids are never deleted or renumbered (specs, cards and PRs reference them). Fixing a bug restores specced behaviour: remove the `Currently violated: baseline Bx` line from the spec and mark the finding `fixed @<sha>` (branch SHA until merge, merged SHA after), collapsed to one line: id, status, one-sentence outcome. Full evidence and root cause stay in the fixing commit/PR. Specs never record fixed bugs.

## Python

- PEP 8; type hints on all signatures.
- Docstrings (public functions/methods/modules): reST, Sphinx-compatible, no type info; `:param` / `:returns` / `:raises` end with period.
- `./run ruff format . && ./run ruff check reveng_ai` clean before commit (CI enforces); config in `pyproject.toml`; no inline ignores without justification comment.
- All new code needs tests. Tests flat in `tests/`, never inline; factories in `tests/_factories/` (re-exported from `tests/__init__.py`) — reuse. Settings `reveng_ai.settings.test`; no custom markers.
- Mock/guard filesystem + external services; never production DB or live APIs.

### Test-review workflow

1. Read tests first; fix weak assertions before running.
2. Run adjusted suite — failure after adjustment = real bug.
3. Fix production code; never weaken a test to force green.

## Django

- Fat models, thin views; business logic in models/managers; cross-cutting logic (email, Excel, S3, reports) in `reveng_ai/services/` — use it, don't duplicate. `select_related` / `prefetch_related` against N+1; `values()` for few columns. Raw SQL only if ORM can't; then `Manager.raw()` / parameterised.
- JSONField payloads validated by pydantic models (`FeeConfig`, `DietaryRequirements`) — extend those, don't bypass validation.
- Class-based views on `WebView` (`reveng_ai/site/views/base.py`: `ViewForAgents` + JSON-LD schema + content hook). Follow the pattern; don't bypass.
- Never edit shipped migration — new one via `./run python manage.py makemigrations reveng_ai`; data migrations in own file, reversible where possible. Drift check before commit: `./run python manage.py makemigrations --check reveng_ai`. Tests run with migrations disabled (`DisableMigrations` in `reveng_ai/settings/test.py`) — schema comes from model definitions.

## Error monitoring (Sentry)

Use the Sentry MCP server to investigate errors proactively when debugging.

- **`regionUrl`**: `https://de.sentry.io`
- **`organizationSlug`**: `ea06`
- **`projectSlugOrId`**: `reveng-ai` (backend service)

Prefer **`resolvedInNextRelease`** over `resolved` — fix ships with next deployment.

### Bug fix workflow

Sentry issue reveals a bug not covered by an existing test — add regression test before/alongside the fix:

1. Reproduce first: failing test against current code, confirming root cause.
2. Fix code to pass.
3. Verify no related paths left uncovered.

Never close a Sentry bug without a corresponding regression test.
