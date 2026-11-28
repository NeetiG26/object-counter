# Proposal 001: OpenAPI docs now, FastAPI migration later

| | |
|---|---|
| **Status** | Proposed |
| **Scope** | Entrypoint layer only (`counter/entrypoints/`) |
| **Affects domain or adapters?** | No |

## 1. Problem

The API is built with plain Flask, which gives us:

1. **No API documentation.** There is no Swagger/OpenAPI page. A new user has to read the source or the README to find out which endpoints exist, which fields they take and what they return. Opening `http://localhost:5000` in a browser returns `404 Not Found`, which looks like a failure even when the service is healthy.
2. **No input validation.** Request parsing is manual:
   ```python
   threshold = float(request.form.get('threshold', 0.5))  # "abc" -> ValueError -> HTTP 500
   uploaded_file = request.files['file']                    # missing  -> KeyError   -> HTTP 400 HTML page
   ```
   Bad client input produces server errors (500) or HTML error pages instead of clear JSON `4xx` responses. A threshold outside `[0, 1]` is silently accepted.
3. **No machine-readable contract.** Without an OpenAPI spec, clients cannot generate SDKs, and contract tests have nothing to check against.

These gaps grow with every new endpoint (for example `POST /predictions`).

## 2. Options considered

| Option | Docs | Validation | Effort | Risk |
|---|---|---|---|---|
| A. Keep plain Flask, validate by hand | No | Manual, per endpoint | Low | Validation logic is duplicated and drifts |
| B. Flask + **flasgger** | Yes (from docstrings) | No | Low | Docs can drift from code |
| C. Flask + **flask-smorest** (marshmallow schemas) | Yes, generated from schemas | Yes, declarative | Low to medium | One more dependency |
| D. Migrate to **FastAPI** | Yes, automatic (`/docs`, `/redoc`) | Yes, from type hints (Pydantic) | Medium | Rewrites the entrypoint layer and the web tests |

## 3. Recommendation: two phases

### Phase 1 (now): Option C, flask-smorest

Smallest change that fixes both gaps:

- Swagger UI served at `/docs`, and the OpenAPI spec at `/openapi.json`.
- Request schemas validate `threshold` (a float between 0 and 1) and require `file`, returning a JSON `422` with field-level errors.
- Response schemas document the shapes of `CountResponse` and `Prediction`.
- No change to the domain, adapters or `config.py`.

### Phase 2 (future): Option D, FastAPI

Worth doing when any of these become true:

- More endpoints, or more teams consuming the API.
- The service moves to async I/O (for example, an async HTTP client to the model server, or calling several models concurrently).
- We standardise new ML services on FastAPI and want consistency.

**Why FastAPI is a good long-term fit for ML services:**

- **Validation and docs come from one source of truth.** Type hints drive request parsing, validation errors and the OpenAPI spec, so docs cannot drift from code.
- **Async support (ASGI).** Lets one worker handle many requests that are waiting on I/O, such as model-server or database calls. Note: this only helps once the outbound calls are async too (for example `httpx.AsyncClient`); with the current synchronous `requests` client, async alone would not make inference faster.
- **Pydantic models** give typed, documented request and response objects.
- **Wide adoption for ML model serving**, so the patterns are familiar to most ML engineers.

**Illustrative sketch (not final code):**

```python
from fastapi import FastAPI, Form, UploadFile

app = FastAPI(title="Object Counter API")

@app.post("/object-count")
def object_count(file: UploadFile, threshold: float = Form(0.5, ge=0.0, le=1.0)):
    return count_action.execute(file.file, threshold)

@app.post("/predictions")
def predictions(file: UploadFile, threshold: float = Form(0.5, ge=0.0, le=1.0)):
    return list_predictions_action.execute(file.file, threshold)

@app.get("/health")
def health():
    return {"status": "ok"}
```

Plain `def` endpoints run in FastAPI's thread pool, so the existing synchronous use cases work unchanged.

## 4. Why the migration is contained

The project follows hexagonal architecture. The web framework lives only in the **entrypoint** layer, which translates HTTP requests into calls on the domain use cases (`CountDetectedObjects`, and the new predictions use case). A framework swap therefore:

- **Changes:** `counter/entrypoints/webapp.py`, `tests/entrypoints/`, `requirements.txt`, the run command (`make run`) and the README.
- **Does not change:** `counter/domain/`, `counter/adapters/`, `counter/config.py`, or the domain and adapter tests.

## 5. Migration plan (Phase 2)

1. Add `fastapi`, `uvicorn` and `python-multipart` (FastAPI needs it for file uploads).
2. Write Pydantic response models that mirror the domain dataclasses (`Box`, `Prediction`, `ObjectCount`, `CountResponse`).
3. Re-implement the endpoints in a new `counter/entrypoints/api.py`, keeping URLs and payloads identical so clients are unaffected.
4. Port the web tests to `fastapi.testclient.TestClient`, and keep the same assertions so they act as a regression check.
5. Run the existing E2E tests against both versions and compare responses.
6. Switch the `make run` target to `uvicorn`, then remove the Flask entrypoint and its dependencies.

## 6. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Behaviour change for existing clients (status codes, error format) | Keep URLs and payloads identical; document that validation errors become `422`; run contract tests before and after |
| Two frameworks in the repo during migration | Keep the overlap short; delete Flask in the same release |
| Extra dependencies | All are widely used and actively maintained; pin versions |
| Team unfamiliar with FastAPI | Small surface (a few endpoints); patterns are standard |

## 7. Effort estimate

- **Phase 1 (flask-smorest):** about half a day, including tests.
- **Phase 2 (FastAPI):** about 1 to 2 days, including test migration and documentation.

## 8. Decision

Proposed: implement Phase 1 as part of this change set; revisit Phase 2 when one of the triggers in section 3 applies.
