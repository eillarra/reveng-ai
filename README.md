# RevEng AI

[![github-tests-badge]][github-tests]
[![codecov-badge]][codecov]
[![license-badge]](LICENSE)

The RevEng AI website uses [Django][django].

## Setup

The application uses [uv][uv] to manage dependencies.

```bash
uv sync --upgrade --group dev
```

## Development

### Run the app

```bash
./run python manage.py runserver
```

### Run the tests

```bash
./run pytest --cov=reveng_ai --cov-report=term
```

### Style guide

Tab size is 4 spaces. Max line length is 120. Run `ruff` before committing any change.

```bash
./run ruff format . && ./run ruff check .
```

### Database

```bash
./run python manage.py makemigrations
./run python manage.py migrate
```

[codecov]: https://app.codecov.io/gh/eillarra/reveng-ai
[codecov-badge]: https://codecov.io/gh/eillarra/reveng-ai/branch/main/graph/badge.svg?token=xZLoEWNzgu
[github-tests]: https://github.com/eillarra/reveng-ai/actions?query=workflow%3Atests
[github-tests-badge]: https://github.com/eillarra/reveng-ai/actions/workflows/tests_py.yml/badge.svg?branch=main
[license-badge]: https://img.shields.io/badge/license-MIT-blue.svg

[django]: https://www.djangoproject.com/
[uv]: https://docs.astral.sh/uv/
