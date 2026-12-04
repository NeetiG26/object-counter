# NIQ Innovation Enablement - Object Counter Challenge

A Flask API that receives an image and a threshold, detects the objects in it, and either counts
them by class (adding to stored running totals) or returns each prediction with its class, score and
bounding box. The repo demonstrates Hexagonal Architecture in an ML-based system, in three layers:

- **entrypoints**: expose the API, validate requests and return responses.
- **adapters**: talk to external services (model servers, databases), translating between their
  formats and the domain objects.
- **domain**: the business logic, independent of HTTP, models and databases.

The default model is SSD MobileNet v2 trained on COCO, from the
[TensorFlow 1 detection model zoo](https://github.com/tensorflow/models/blob/master/research/object_detection/g3doc/tf1_detection_zoo.md),
served by TensorFlow Serving. A PyTorch model (SSDLite320 MobileNetV3, also COCO) can be used instead.

## Submission overview

| Task | What was done | Where |
|---|---|---|
| 1. Predictions endpoint | `POST /predictions` returns the predictions over the threshold, without changing the stored counts | `counter/domain/actions.py`, `counter/entrypoints/webapp.py`, `tests/` |
| 2. Relational database adapter | `CountPostgresRepo` for PostgreSQL, selected with `COUNT_REPO=postgres` | `counter/adapters/count_repo.py`, `resources/db/init.sql` |
| 3. Review and proposed improvements | Prioritised list of improvements | [`Task_3.md`](Task_3.md) |
| 4. Implemented improvements | Input validation with JSON errors; one-command setup (Makefile and Docker Compose); docstrings and comments | `counter/entrypoints/webapp.py`, `Makefile`, `docker-compose.yml` |
| 5. Multiple internal models | Proposed changes to the project setup | [`Task_5_outline.md`](Task_5_outline.md) |
| 6b. Models from other frameworks | PyTorch detector implemented; ONNX, Triton and a model registry proposed | `counter/adapters/object_detector.py`, [`Task_6B_outline.md`](Task_6B_outline.md) |

## Quick start

Requirements: Python 3.11+, Docker with Docker Compose v2 (see [Docker setup](#docker-setup)) and `make`.
On Windows, use WSL for `make`, or follow the [PowerShell steps](#windows-powershell) in Manual setup.
`make setup` checks these first and says what is missing.

```bash
make setup   # install the dependencies, download the models, start TF Serving, PostgreSQL and MongoDB
make prod    # asks which model and database to use, then starts the API on http://localhost:5000
```

| Command | What it does |
|---|---|
| `make setup` | Creates `.venv`, installs the dependencies, downloads the TensorFlow and PyTorch models, starts the services in Docker and waits until they are ready. Safe to run again |
| `make dev` | Starts the API with fake services, no Docker needed |
| `make prod` | Starts the API with the real services. Asks for the model (`tfs` or `torch`) and the database (`mongo` or `postgres`); press Enter for the defaults, `tfs` and `mongo`. To skip the questions: `make prod DETECTOR=torch COUNT_REPO=postgres` |
| `make test` | Runs the tests (no services needed) |
| `make down` | Stops and removes the containers. Stored counts are kept |

Stop the API with Ctrl+C. To try it, see [Call the service](#call-the-service).

> [!NOTE]
> **Scope:** this setup is for running and testing the app locally. `make prod` uses the real
> services (TF Serving and a database in Docker) instead of fakes; it does not deploy anything.
> Deploying to servers (container images, a production WSGI server such as gunicorn, secrets
> management and monitoring) is out of scope.

### Docker setup

Docker Compose v2 is needed; `docker compose version` should print a 2.x version.

**macOS**, either:

- [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/), which includes Compose.
  On Apple Silicon, enable Settings > General > *Use Rosetta for x86_64/amd64 emulation on Apple Silicon*.
- Or [Colima](https://github.com/abiosoft/colima), a free command-line alternative, with Homebrew:

  ```bash
  brew install colima docker docker-compose
  mkdir -p ~/.docker/cli-plugins
  ln -sfn "$(brew --prefix)/opt/docker-compose/bin/docker-compose" ~/.docker/cli-plugins/docker-compose
  colima start --vm-type vz --vz-rosetta   # on Intel Macs: colima start
  ```

The official TF Serving image is built for amd64 only, so on Apple Silicon it needs Rosetta
(the setting above, or Colima's `--vz-rosetta`); without it, TF Serving crashes with `Illegal instruction`.

**Linux** (command line; Docker Desktop is not needed): install
[Docker Engine](https://docs.docker.com/engine/install/) with the Compose plugin, for example on
Ubuntu or Debian:

```bash
curl -fsSL https://get.docker.com | sh     # Docker Engine and the Compose plugin
sudo usermod -aG docker $USER              # run docker without sudo; log out and in again
sudo systemctl enable --now docker
```

> [!TIP]
> If `make setup` fails with "port is already allocated", another container is using port 8501,
> 5432 or 27017. Find it with `docker ps` and stop it with `docker stop <name>`.

## Call the service

Run these commands from the project root, because the image paths are relative.

Both endpoints accept the same `multipart/form-data` fields:

| Field | Required | Description |
|---|---|---|
| `file` | Yes | The image to analyse |
| `threshold` | No (default `0.5`) | Minimum confidence score, from 0 to 1. A prediction is kept when its score is **greater than or equal to** the threshold |

### Count objects: `POST /object-count`

Counts the objects detected in the image by class, adds them to the stored totals, and returns both.

```bash
curl -F "threshold=0.9" -F "file=@resources/images/boy.jpg" http://localhost:5000/object-count
curl -F "threshold=0.9" -F "file=@resources/images/cat.jpg" http://localhost:5000/object-count
curl -F "threshold=0.9" -F "file=@resources/images/food.jpg" http://localhost:5000/object-count
```

### List predictions: `POST /predictions`

Returns every prediction whose score is over the threshold, with its class, score and bounding box.
Unlike `/object-count`, this endpoint is read-only: it does **not** update the stored totals.

```bash
curl -F "threshold=0.5" -F "file=@resources/images/boy.jpg" http://localhost:5000/predictions
```

Example response (values are illustrative):

```json
{
  "predictions": [
    {
      "class_name": "person",
      "score": 0.97,
      "box": {"xmin": 0.12, "ymin": 0.05, "xmax": 0.63, "ymax": 0.98}
    }
  ]
}
```

- Predictions are returned in the order the model produces them (highest score first for the bundled models).
- Box coordinates are normalised to the range 0 to 1, relative to the image width (`x`) and height (`y`). Multiply by the image size to get pixels.
- The response is wrapped in a `predictions` object so that fields can be added later without breaking clients.

### Errors

Invalid input is rejected before any detection runs, with status `400` and a JSON body that names the problem:

```bash
curl -F "threshold=abc" -F "file=@resources/images/boy.jpg" http://localhost:5000/predictions
# {"error": "'threshold' must be a number from 0 to 1"}
```

| Cause | Status | `error` |
|---|---|---|
| `file` is missing | `400` | `'file' is required` |
| `file` is not an image | `400` | `'file' must be an image, for example JPEG or PNG` |
| `threshold` is not a number, or is outside 0 to 1 | `400` | `'threshold' must be a number from 0 to 1` |
| Unknown URL, or wrong HTTP method | `404`, `405` | Flask's description of the error |

## Configuration

The app is configured with environment variables. `make prod` sets `ENV=prod`, `DETECTOR` and
`COUNT_REPO` for you; the other defaults match the services in `docker-compose.yml`.

| Variable | Default | Used when |
|---|---|---|
| `ENV` | `dev` | Always. `dev` uses fakes (no services needed); `prod` uses the real services |
| `DETECTOR` | `tfs` | `ENV=prod`. Either `tfs` (TensorFlow Serving) or `torch` (PyTorch, runs inside the app) |
| `TFS_HOST`, `TFS_PORT`, `MODEL_NAME` | `localhost`, `8501`, `ssd_mobilenet_v2` | `DETECTOR=tfs` |
| `COUNT_REPO` | `mongo` | `ENV=prod`. Either `mongo` or `postgres` |
| `MONGO_HOST`, `MONGO_PORT`, `MONGO_DB` | `localhost`, `27017`, `prod_counter` | `COUNT_REPO=mongo` |
| `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB` | `localhost`, `5432`, `counter` | `COUNT_REPO=postgres` |
| `POSTGRES_USER`, `POSTGRES_PASSWORD` | `counter`, `counter` | `COUNT_REPO=postgres` |

- **PyTorch model** (`DETECTOR=torch`): TF Serving is not used. `make setup` downloads the weights
  (about 14 MB) to `~/.cache/torch/hub/checkpoints/` and checks them against their published hash;
  without that step, the app downloads them on its first start.
- **Credentials** are for local development only. In other environments, provide them through the
  `POSTGRES_*` variables or a secrets manager, never in code.

To look at the stored counts:

```bash
docker compose exec mongo mongosh prod_counter --quiet --eval 'db.counter.find({}, {_id: 0}).toArray()'
docker compose exec postgres psql -U counter -d counter -c "SELECT * FROM object_counts;"
```

## Manual setup (reference)

These are the steps that `make setup` and `make prod` automate. Run them from the project root.

### Linux & MacOS

**1. Virtualenv** (Python 3.11 or later, required by PyTorch):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=.
```

> [!TIP]
> On Linux, `pip install torch` also downloads several GB of NVIDIA CUDA libraries. On a machine
> without an NVIDIA GPU, install the much smaller CPU-only build first:
> ```bash
> pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 torchvision==0.29.2
> pip install -r requirements.txt
> ```

**2. Models.** The TensorFlow model goes to `tmp/model/ssd_mobilenet_v2/1/saved_model.pb`:

```bash
mkdir -p tmp/model/ssd_mobilenet_v2/1
curl -fL -o tmp/model.tar.gz \
  http://download.tensorflow.org/models/object_detection/ssd_mobilenet_v2_coco_2018_03_29.tar.gz
tar -xzf tmp/model.tar.gz -C tmp
mv tmp/ssd_mobilenet_v2_coco_2018_03_29/saved_model/saved_model.pb tmp/model/ssd_mobilenet_v2/1/
rm -rf tmp/model.tar.gz tmp/ssd_mobilenet_v2_coco_2018_03_29
```

The PyTorch weights (only for `DETECTOR=torch`):

```bash
python -c "from torchvision.models.detection import SSDLite320_MobileNet_V3_Large_Weights as W; W.COCO_V1.get_state_dict(progress=True, check_hash=True)"
```

**3. Services.** `docker-compose.yml` defines TF Serving, PostgreSQL and MongoDB with pinned
versions, health checks and named volumes for the data:

```bash
docker compose up -d --wait                         # all services
docker compose up -d --wait tfserving postgres      # or only the ones you need
```

PostgreSQL runs `resources/db/init.sql` the first time its data volume is created, which creates
the `object_counts` table. To run it again against an existing database (it is safe to repeat):

```bash
docker compose exec -T postgres psql -U counter -d counter < resources/db/init.sql
```

**4. Run the API:**

```bash
python -m counter.entrypoints.webapp                                     # fakes
ENV=prod python -m counter.entrypoints.webapp                            # TF Serving + MongoDB
ENV=prod DETECTOR=torch COUNT_REPO=postgres python -m counter.entrypoints.webapp
```

**5. Stop the services** with `docker compose down`; add `-v` to also delete the stored counts.

### Windows (PowerShell)

(Suggested by Claude; not tested, as no Windows environment was available.)

The same steps in PowerShell, with Docker Desktop for Windows. `curl.exe` and `tar` come with
Windows 10 and later; type `curl.exe` rather than `curl`, which Windows PowerShell maps to a
different command.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:PYTHONPATH = "."

# TensorFlow model
New-Item -ItemType Directory -Force tmp\model\ssd_mobilenet_v2\1 | Out-Null
curl.exe -fL -o tmp\model.tar.gz http://download.tensorflow.org/models/object_detection/ssd_mobilenet_v2_coco_2018_03_29.tar.gz
tar -xzf tmp\model.tar.gz -C tmp
Move-Item tmp\ssd_mobilenet_v2_coco_2018_03_29\saved_model\saved_model.pb tmp\model\ssd_mobilenet_v2\1\
Remove-Item -Recurse -Force tmp\model.tar.gz, tmp\ssd_mobilenet_v2_coco_2018_03_29

# Services, then the API
docker compose up -d --wait
$env:ENV = "prod"            # optionally also $env:DETECTOR = "torch", $env:COUNT_REPO = "postgres"
python -m counter.entrypoints.webapp
```

Stop the API with Ctrl+C and the services with `docker compose down`.

## Run the tests

```bash
make test   # or, inside the activated virtualenv: pytest
```

The tests need no running services:

- `tests/domain/`: the use cases and counting logic, with mocks.
- `tests/entrypoints/`: both endpoints and the input validation, in dev mode (fakes).
