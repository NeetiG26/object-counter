# Task 3: Proposed improvements

Improvements found while setting up, running and reading the project, in priority order.

| # | Improvement | Why it matters |
|---|---|---|
| 1 | **Input validation and JSON errors** (implemented) | `threshold=abc` returns a 500, a missing file returns an HTML 400, and a threshold of 5 is accepted |
| 2 | **One-command setup** (Makefile + docker-compose, pinned images, health checks) (implemented) | Setup takes about 10 manual steps, and several of them fail on macOS or in paths with spaces |
| 3 | **API docs** (flask-smorest now, FastAPI later) | There are no Swagger docs and no machine-readable contract |
| 4 | **Health check and production server** | `/` returns a 404, and the app runs on Flask's debug server |
| 5 | **Packaging** (`pyproject.toml`, lock file, dev dependencies split out, Python version declared) | Installs aren't reproducible, and you need `PYTHONPATH=.` in every terminal |
| 6 | **Fail fast when a dependency is down** (timeouts plus a 503) | A stopped Postgres hangs requests for about 30 s, and TF Serving calls have no timeout |
| 7 | **Stop saving a debug image on every request** (opt-in setting) | Fills the disk, slows every request, and crashes requests when `tmp/` is missing |
| 8 | **Config robustness** (int ports, an explicit dict instead of the `globals()` lookup) | Ports set through env vars are strings, and an unknown `ENV` raises a `KeyError` |
| 9 | **Code quality** (logging instead of print, Mongo client reused, `np.asarray(image.convert("RGB"))`) | Runs faster and handles grayscale and RGBA images |
| 10 | **Docstrings and comments** (implemented) | The original code had none. Ports, use cases and adapters now state their contract (e.g. boxes normalised 0 to 1, TF Serving's `[ymin, xmin, ymax, xmax]` reordered), with short *why* comments at non-obvious points |
| 11 | **Small fixes** | README says the wrong model source, `.DS_Store` is tracked, and a test asserts only that the response is not `None` |
