# Review notes: small findings

A running list of small issues found while setting up and reading the project.
These feed into the Task 3 write-up (proposed improvements); some will be fixed
as part of Task 4.

**Status:** `Open` = not fixed yet, `Fixed` = done (note the commit).
**Verified** = reproduced or confirmed against the source, not just suspected.

## Repository hygiene

| # | Finding | Fix | Verified | Status |
|---|---|---|---|---|
| H1 | `.DS_Store` (macOS Finder metadata) was shipped in the original code and is tracked by git | Add `.DS_Store` to `.gitignore` and untrack it with `git rm --cached .DS_Store` | Yes | Open |
| H2 | `.pytest_cache/` and `__pycache__/` folders are not ignored (only `*.pyc` is) | Add both to `.gitignore` | Yes | Open |
| H3 | Debug images are written to `tmp/debug/` on every request | Covered by `tmp/.gitignore`; the real fix is making debug output opt-in (see C4) | Yes | Open |
| H4 | `pytest` is listed in `requirements.txt` with runtime dependencies | Split into `requirements.txt` (runtime) and `requirements-dev.txt` (tests, linting) | Yes | Open |

## Setup and README

| # | Finding | Fix | Verified | Status |
|---|---|---|---|---|
| S1 | `lscpu` is Linux-only; the TF Serving command fails on macOS | Use `sysctl -n hw.physicalcpu` on macOS, or hide the difference in a Makefile target | Yes | Open |
| S2 | `source=$(pwd)/tmp/model` is unquoted, so the bind mount breaks when the path contains a space | Quote it: `source="$(pwd)/tmp/model"` | Yes | Open |
| S3 | `TENSORFLOW_INTRA_OP_PARALLELISM` is passed as an env var, but the official image's entrypoint (`/usr/bin/tf_serving_entrypoint.sh`) never reads it, so the tuning silently does nothing | Pass server flags after the image name: `--tensorflow_intra_op_parallelism=N --tensorflow_inter_op_parallelism=2` | Yes (read the entrypoint script) | Open |
| S4 | `OMP_NUM_THREADS` probably has little effect on the standard (non-MKL) image | Check before claiming; drop it if it has no effect | No | Open |
| S5 | On Apple Silicon the amd64-only `tensorflow/serving` image crashes with `Illegal instruction (core dumped)` | Document: enable Rosetta in Docker Desktop and run with `--platform linux/amd64` | Yes (crash reproduced) | Open |
| S6 | The README says the model comes from Kaggle (OpenImages SSD MobileNet v2), but the commands download the COCO SSD MobileNet v2 model | Correct the description and link | Yes | Open |
| S7 | Docker images use `:latest` (`mongo`, `tensorflow/serving`), so setup is not reproducible over time | Pin versions, for example `mongo:7` and a specific TF Serving tag | Yes | Open |
| S8 | `docker run --rm -d` hides startup crashes: the container and its logs disappear | Mention `docker logs` and how to debug; use docker-compose with health checks | Yes | Open |
| S9 | `chmod -R 777 tmp/model` is broader than needed | Remove it, or use read-only permissions | Yes | Open |
| S10 | Port 5000 is hard-coded and clashes with macOS AirPlay Receiver (`Address already in use`) | Make the port configurable (for example a `PORT` env var) with a non-conflicting default | Yes | Open |
| S11 | The `curl` examples use relative paths (`@resources/images/...`), so they only work from the project root | State it in the README, or add a `make` target | Yes | Open |
| S12 | `export PYTHONPATH=.` must be repeated in every new terminal | Package the project (`pyproject.toml` + `pip install -e .`) or set it in the Makefile | Yes | Open |
| S13 | The Mongo container has no volume, so stored counts are lost when it stops | Fine for local dev, but say so; add a named volume in docker-compose | Yes | Open |
| S14 | Pinned `numpy==1.26.4` may not install on Python 3.13 | State the supported Python versions (for example 3.10 to 3.12) | No | Open |
| S15 | Many manual setup steps (model download, two containers, venv) | Consolidate into a Makefile and docker-compose (required by the brief) | Yes | Open |

## API

| # | Finding | Fix | Verified | Status |
|---|---|---|---|---|
| A1 | No route at `/` and no health check; opening the app in a browser shows `404 Not Found`, which looks like a failure | Add `GET /health` | Yes | Open |
| A2 | No Swagger/OpenAPI docs | See `docs/proposals/001-fastapi-and-openapi.md` | Yes | Open |
| A3 | No input validation: a non-numeric `threshold` gives a 500, a missing `file` gives an HTML 400, and thresholds outside 0 to 1 are accepted | Validate inputs and return JSON `4xx` errors | Code reading | Open |
| A4 | `app.run(debug=True)` is the Flask development server with the debugger on | Use gunicorn for anything beyond local development; make debug configurable | Code reading | Open |

## Code

| # | Finding | Fix | Verified | Status |
|---|---|---|---|---|
| C1 | `MONGO_PORT` / `TFS_PORT` are strings when set through env vars; `MongoClient` expects an int | Convert with `int(...)` | Code reading | Open |
| C2 | `get_count_action()` builds a function name from `ENV` and looks it up in `globals()`; an unknown `ENV` raises `KeyError` | Use an explicit dict of environments with a clear error | Code reading | Open |
| C3 | `CountMongoDBRepo` creates a new `MongoClient` on every call, with no connection reuse | Create the client once in `__init__` | Code reading | Open |
| C4 | Debug images are drawn and saved on every request, because `__debug__` is always `True` unless Python runs with `-O` | Make debug output an explicit config flag, off by default | Code reading | Open |
| C5 | `print()` is used instead of logging | Use the `logging` module | Code reading | Open |
| C6 | `requests.post` to TF Serving has no timeout and does not check the HTTP status | Add a timeout and `raise_for_status()`, and reuse a `requests.Session` | Code reading | Open |
| C7 | The label map and font are opened with paths relative to the working directory | Resolve paths relative to the module (`Path(__file__).parent`) | Code reading | Open |
| C8 | `np.array(image.getdata()).reshape(h, w, 3)` is slow and fails for grayscale or RGBA images | `np.asarray(image.convert("RGB"))` | Code reading | Open |
| C9 | The request body is built by string-formatting a large Python list into JSON | Use `json=` / `json.dumps`, or a compact (base64 or gRPC) input | Code reading | Open |
| C10 | Type hints such as `object_classes: List[str] = None` should be `Optional[List[str]]` | Fix the hints | Code reading | Open |
| C11 | `debug.draw()` has an unused counter variable `i` | Remove it | Code reading | Open |
| C12 | `count()` uses `reduce` with a module-level helper | `collections.Counter` is simpler | Code reading | Open |

## Tests

| # | Finding | Fix | Verified | Status |
|---|---|---|---|---|
| T1 | `test_webapp.py` sends an unused `model_name` field | Remove it | Code reading | Open |
| T2 | `test_webapp.py` only asserts the response is not `None` | Assert the response body | Code reading | Open |
| T3 | Only fakes are tested; there are no adapter, integration or end-to-end tests | Covered by Task 6a | Code reading | Open |

## Ideas for later tasks

- `tmp/.gitignore` already keeps `model/model_config.config`. TF Serving can load
  **several models** from one model config file (`--model_config_file`), which is
  relevant to Task 5 (multiple internal models).
