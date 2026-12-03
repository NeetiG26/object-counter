# Task 5: Using multiple internal (non-public) models

**Goal:** let the app use several internally trained models without changing the domain code.
Internal models never go into git or public Docker images. Each model is described in one file, the
catalog (`models.yaml`). It is fetched from private storage and checked against its sha256. Config
selects which model a deployment uses. Public models keep working the same way.

```mermaid
flowchart LR
    TRAIN["Training pipeline"] -->|writes new versions| BUCKET[("Private bucket<br/>internal models")]
    PUB["Public sources"]

    CAT["models.yaml<br/>version, sha256, input and output contract"]

    CAT -->|PR| CI["CI<br/>make models-check"]
    BUCKET --> FETCH
    PUB --> FETCH
    CAT --> FETCH["make models-fetch MODEL=name<br/>download only the chosen model<br/>and verify sha256"]
    FETCH --> FILES["tmp/model/name/version"]

    CAT --> CONFIG["config.py<br/>MODEL"]
    FILES --> CONFIG
    CONFIG --> ADAPTER["One ObjectDetector adapter<br/>TFS, Torch or ONNX"]
    ADAPTER --> API["Object counter API<br/>domain unchanged"]

    CI -.->|fetches new or changed models, then validate and smoke test| FETCH
```

Solid arrows: data flow. At startup a deployment fetches only its own model. Dashed arrow: CI runs the
same fetch step for new or changed catalog entries.

## Changes at a glance

| File or feature | New or changed | Purpose |
|---|---|---|
| `models.yaml` | New | The catalog: version, sha256, labels, `input` and `output_format` for every model |
| Private bucket and access | New (cloud) | Stores internal models; each deployment reads only its own model |
| `scripts/fetch_model.py` | New | Downloads a model and checks its sha256 |
| `scripts/validate_models.py` | New | Validates the catalog's fields and runs each model on sample images |
| `Makefile` | New | `models-fetch`, `models-check`, `run MODEL=name` targets |
| `counter/config.py` | Changed | Reads `MODEL` and creates the matching detector from the catalog |
| Dependencies (`requirements` / extras) | Changed | One install option per framework (`.[tf]`, `.[torch]`, `.[onnx]`) |
| Entrypoint | New | Fetches the deployment's model before the app starts, so Docker images contain no models |
| CI workflow | New | Runs `make models-check` and `make test` on pull requests |
| `README.md` | Changed | Catalog, access and `make` targets |
| Domain (`counter/domain/`) | **Unchanged** | Counting logic and the `predict(image)` port stay the same |

## Setup changes

### 1. Model catalog: `models.yaml`

One entry per model with its exact version and checksum, so every environment gets the same files.

```yaml
models:

  ssd_mobilenet_v2:                 # public, also used by the tests
    source: public
    uri: http://download.tensorflow.org/models/object_detection/ssd_mobilenet_v2_coco_2018_03_29.tar.gz
    version: 1
    sha256: 4a1b...
    licence: <checked licence>
    framework: tensorflow
    format: savedmodel
    labels: mscoco_label_map.json
    input: {color: RGB, dtype: uint8}     # the model resizes internally
    output_format: tf_object_detection    # [ymin, xmin, ymax, xmax], normalised

  price_tags:                       # internal
    source: internal
    uri: gs://<company>-models/object-detection/internal/price_tags/3
    version: 3
    sha256: 9c1e...
    framework: pytorch
    format: onnx                    # exported by the training pipeline (see Security note)
    labels: labels.json
    input: {size: [320, 320], color: RGB, normalize: imagenet}
    output_format: torchvision      # [xmin, ymin, xmax, ymax], pixels
```

- `input` (preprocessing) and `output_format` are the model's contract. Missing preprocessing is a
  common source of silent accuracy bugs, so it lives in the catalog, not in code.
- Whoever edits the catalog sets `version` and `sha256`. A published version is never overwritten.
- Rollback: restore the previous `version` and `sha256`, open a pull request, redeploy.

### 2. Private storage and access

- Internal models live in a private bucket (e.g. GCS or S3), one immutable folder per version.
- No credentials in the repo or Docker images. Each person or service signs in with its own account.
- Each deployment can read only its own model. Use a bucket per project, or a permission limited to
  that model's folder.

| Who | Authenticates with | Access |
|---|---|---|
| Anyone (public models) | Nothing | Public sources |
| Developers | Cloud CLI login | Read internal models |
| CI | Its own cloud account (no key files) | Read |
| Training pipeline | Its service account | Write `internal/` only |
| Production | Workload service account | Read its own model |

### 3. Fetching models: `scripts/fetch_model.py` (`make models-fetch`)

- `make models-fetch MODEL=price_tags` downloads that model to `tmp/model/<name>/<version>/`.
  This folder is already git-ignored. It then checks the files against their sha256.
- Without `MODEL`, it fetches every model in the catalog.
- Public models need no login; internal ones use the caller's credentials. Without access, the fetch
  fails with a clear message.
- Replaces the README's manual `curl` steps.

### 4. App configuration

- `config.py` reads `MODEL` and finds that model in the catalog. Its `framework` and `format` decide
  which `ObjectDetector` adapter is created:

  | `framework` / `format` | Adapter |
  |---|---|
  | `tensorflow` / `savedmodel` | `TFSObjectDetector` (existing) |
  | `pytorch` | `TorchObjectDetector` (task 6b) |
  | `onnx` (any framework exported to it) | `ONNXObjectDetector` (proposed in task 6b) |

- Adapters take the label map, preprocessing and `output_format` converter from the catalog.
- One model per deployment. Several models means several deployments of the same Docker image.
- No domain changes: the port stays `predict(image) -> List[Prediction]`.
- Unknown model, missing files or a bad checksum stop the app at startup.

### 5. Dependencies

Split per framework as optional extras (e.g. `.[tf]`, `.[torch]`, `.[onnx]`). A Docker image then
contains only the framework its model needs.

### 6. Container

The entrypoint runs `make models-fetch MODEL=$MODEL` before starting the app. Docker images therefore
contain no models. Trade-off: startup is slower, and the app cannot start if the bucket is unreachable.
The alternative is building the model into a private Docker image.

### 7. CI checks

1. `make models-check` runs `scripts/validate_models.py`:
   - Validates the catalog: required fields, licence for public models, `input` and `output_format`.
   - Fetches new or changed models with read-only credentials.
   - Runs each one on a few sample images. Each prediction needs a class from the labels, a box
     inside the image and a score between 0 and 1.
2. `make test`: unit and integration tests on the public model, so they run for everyone.

### 8. README

Documents the catalog, how to get access, and the `make` targets:
`make models-fetch [MODEL=name]`, `make models-check`, `make test`, `make run MODEL=name`.

## Security note

- **Model files can contain code.** Some PyTorch model files can run hidden code when loaded. The
  training pipeline saves models as ONNX or safetensors, which cannot. If a PyTorch file must be
  loaded, use `weights_only=True`.
- The sha256 proves a file was not changed after publishing, not that it was safe to begin with.
- Internal models never go into git or public Docker images.

## Out of scope for now

- A lock tool that resolves "latest" versions, 
- automatic mirroring of public models, 
- a managed model registry  
- endpoints (e.g. Vertex AI) with automatic deployment,  
- monitoring with alerts. 
These are worth adding when there are many models or teams; managed endpoints also add always-on cost per
model and tie the setup to one cloud.
