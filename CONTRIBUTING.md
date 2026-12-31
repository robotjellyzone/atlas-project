# Contributing

Thank you for your interest in contributing to Atlas.

## Before you start

- Use Python 3.11 or newer.
- Keep changes focused and include tests for behavior changes.
- Do not commit API keys, `.env` files, raw Olist data, generated databases, caches, virtual environments, or generated artifacts.

## Local setup

```bash
python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
# .venv\Scripts\Activate.ps1

python -m pip install -e ".[dev,agents,mcp,observability]"
cp .env.example .env
```

Prepare and validate the local Olist data:

```bash
make prepare
make quality
```

The Olist source CSV files must be downloaded and placed in `data/raw/olist/`.

## Development workflow

1. Create a branch for your change.
2. Make the smallest complete change needed.
3. Add or update focused tests.
4. Run formatting and validation checks.
5. Review the diff for secrets and generated files.
6. Submit a pull request with a clear description of the problem and solution.

## Validation

Run the relevant checks before submitting:

```bash
make lint
make test
make eval
```

For data changes, also run:

```bash
make prepare
make quality
make warehouse
```

## Pull request guidance

Please include:

- The motivation for the change.
- A summary of implementation details.
- Tests performed.
- Any setup or configuration changes.
- Screenshots or recordings for dashboard/UI changes.

Keep the pull request scoped to one issue or feature. Update the README or related documentation when setup, behavior, or usage changes.
