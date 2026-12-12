# onyourside-detroit

## Run / test / lint
- Run: source .venv/bin/activate && streamlit run app.py
- Test: python -m unittest discover -s tests && python test_pipeline.py
- Lint: ruff check . && ruff format --check .

## Rules
- Push only to verified private GitHub repositories. Check the push URL and visibility before pushing. Never bypass safety hooks.
- Keep credentials server-side in ignored local files. Only blank placeholders belong in .env.example.
- Never commit secrets, datasets or scraped output. Use `data/` and `outputs/` (gitignored).
- Work on branches; keep `main` clean. Done means tests pass and the changed behaviour was actually run.
- Keep this file short. Add a rule only after the same mistake happens twice.
