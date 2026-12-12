# onyourside-detroit

## Run / test / lint
- Run: uv run python -m onyourside_detroit   # TODO set the real entry point
- Test: uv run --with pytest pytest
- Lint: uvx ruff check . && uvx ruff format --check .

## Rules
- Push only to verified private GitHub repositories. Check the push URL and visibility before pushing. Never bypass safety hooks.
- Keep credentials server-side in ignored local files. Only blank placeholders belong in .env.example.
- Never commit secrets, datasets or scraped output. Use `data/` and `outputs/` (gitignored).
- Work on branches; keep `main` clean. Done means tests pass and the changed behaviour was actually run.
- Keep this file short. Add a rule only after the same mistake happens twice.
