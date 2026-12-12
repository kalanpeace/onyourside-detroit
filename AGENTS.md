# onyourside-detroit

## Run / test / lint
- Run: ./start.sh for localhost:3000 and the local walkthrough on port 3001
- Test: ./check.sh for offline checks, ./check.sh --live for paid API checks and Brave
- Lint: pip install -r requirements-dev.txt && ruff check . && ruff format --check .

## Rules
- Push only to verified private GitHub repositories. Check the push URL and visibility before pushing. Never bypass safety hooks.
- Keep credentials server-side in ignored local files. Only blank placeholders belong in .env.example.
- Never commit secrets, datasets or scraped output. Use `data/` and `outputs/` (gitignored).
- Work on branches; keep `main` clean. Done means tests pass and the changed behaviour was actually run.
- Keep this file short. Add a rule only after the same mistake happens twice.
