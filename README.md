# RevEng AI

[![github-tests-badge]][github-tests]
[![license-badge]](LICENSE)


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


[github-tests]: https://github.com/eillarra/reveng-ai/actions?query=workflow%3Atests
[github-tests-badge]: https://github.com/eillarra/reveng-ai/actions/workflows/tests_py.yml/badge.svg?branch=main
[license-badge]: https://img.shields.io/badge/license-MIT-blue.svg

[uv]: https://docs.astral.sh/uv/
