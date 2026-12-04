# NIQ Innovation Enablement - Object Counter Challenge

The goal of this repo is demonstrate how to apply Hexagonal Architecture in a ML based system.

This application consists in a Flask API that receives an image and a threshold and returns the number of objects detected in the image.

The application is composed of three layers:

- **entrypoints**: Exposes the API and receives the requests. It is also responsible for validating the requests and returning the responses.

- **adapters**: Communicates with external services. It is responsible for translating the domain objects to the external services objects and vice-versa.

- **domain**: Business logic. It is responsible for orchestrating the calls to the external services and for applying the business rules.

The model used in this example has been taken from 
[Kaggle](https://www.kaggle.com/models/google/mobilenet-v2/tensorFlow1/openimages-v4-ssd-mobilenet-v2/1)


## Instructions to setup the model (Unix)
```bash
mkdir -p tmp/model/ssd_mobilenet_v2/1
curl -L -o tmp/model.tar.gz \
  http://download.tensorflow.org/models/object_detection/ssd_mobilenet_v2_coco_2018_03_29.tar.gz
tar -xzvf tmp/model.tar.gz -C tmp/model
mv \
    tmp/model/ssd_mobilenet_v2_coco_2018_03_29/saved_model/saved_model.pb \
    tmp/model/ssd_mobilenet_v2/1
chmod -R 777 tmp/model
rm tmp/model.tar.gz
rm -rf tmp/model/ssd_mobilenet_v2_coco_2018_03_29
```

By the end you should have the following structure:
 ```
 tmp/
  model/
    ssd_mobilenet_v2/
        1/
        saved_model.pb
 ```

## Setup and run Tensorflow Serving

### For unix systems
```bash
num_physical_cores=$(lscpu --all --parse=SOCKET,CORE | grep -v '^#' | uniq | wc -l)

docker run --rm -d \
    --name=tfserving \
    -p 8501:8501 \
    --mount type=bind,source=$(pwd)/tmp/model,target=/models \
    -e OMP_NUM_THREADS=$num_physical_cores \
    -e TENSORFLOW_INTRA_OP_PARALLELISM=$num_physical_cores \
    -e MODEL_NAME=ssd_mobilenet_v2 \
    tensorflow/serving
```

### For Windows (Powershell)
```powershell
$num_physical_cores=(Get-WmiObject Win32_Processor | Select-Object NumberOfCores).NumberOfCores

docker run --rm -d `
    --name=tfserving `
    -p 8501:8501 `
    -v "$pwd\tmp\model:/models" `
    -e OMP_NUM_THREADS=$num_physical_cores `
    -e TENSORFLOW_INTRA_OP_PARALLELISM=$num_physical_cores `
    -e MODEL_NAME=ssd_mobilenet_v2 `
    tensorflow/serving
```

## Running the count database

The object counts can be stored in **MongoDB** (default) or **PostgreSQL**. You only need the one you plan to use.

### MongoDB

```bash
docker run --rm --name test-mongo -p 27017:27017 -d mongo:latest
```

### PostgreSQL

Run from the project root. The `resources/db/init.sql` script is mounted into the container and creates the
`object_counts` table automatically the first time the database starts.

```bash
docker run --rm -d --name test-postgres -p 5432:5432 \
    -e POSTGRES_USER=counter \
    -e POSTGRES_PASSWORD=counter \
    -e POSTGRES_DB=counter \
    -v "$(pwd)/resources/db/init.sql:/docker-entrypoint-initdb.d/init.sql:ro" \
    postgres:16
```

To (re)create the table manually, for example against a database that already existed:

```bash
docker exec -i test-postgres psql -U counter -d counter < resources/db/init.sql
```

The script uses `CREATE TABLE IF NOT EXISTS`, so running it again is safe.

To look at the data:

```bash
docker exec -it test-postgres psql -U counter -d counter -c "SELECT * FROM object_counts;"
```

> [!NOTE]
> These credentials are for local development only. In other environments, provide them through
> the `POSTGRES_*` environment variables (or a secrets manager), never in code.

## Setup virtualenv (Python >= 3.11)

PyTorch requires Python 3.11 or later.

Unix:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=.
```

Powershell:
```powershell
python3 -m venv .venv
.venv\scripts\Activate.ps1
pip install -r requirements.txt
$Env:PYTHONPATH = "."
```

> [!TIP]
> On Linux, `pip install torch` also downloads several GB of NVIDIA CUDA libraries. On a machine
> without an NVIDIA GPU, install the much smaller CPU-only build first:
> ```bash
> pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 torchvision==0.29.2
> pip install -r requirements.txt
> ```


## Run the application

### Using fakes
```bash
python -m counter.entrypoints.webapp
```

### Using real services in docker containers

Unix
```bash
ENV=prod python -m counter.entrypoints.webapp
```
Powershell: 
```powershell
$env:ENV = "prod"
python -m counter.entrypoints.webapp
```

To store the counts in PostgreSQL instead of MongoDB, set `COUNT_REPO`:

```bash
ENV=prod COUNT_REPO=postgres python -m counter.entrypoints.webapp
```

| Variable | Default | Used when |
|---|---|---|
| `DETECTOR` | `tfs` | `ENV=prod`. Either `tfs` (TensorFlow Serving) or `torch` (PyTorch) |
| `TFS_HOST`, `TFS_PORT`, `MODEL_NAME` | `localhost`, `8501`, `ssd_mobilenet_v2` | `DETECTOR=tfs` |
| `COUNT_REPO` | `mongo` | `ENV=prod`. Either `mongo` or `postgres` |
| `MONGO_HOST`, `MONGO_PORT`, `MONGO_DB` | `localhost`, `27017`, `prod_counter` | `COUNT_REPO=mongo` |
| `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB` | `localhost`, `5432`, `counter` | `COUNT_REPO=postgres` |
| `POSTGRES_USER`, `POSTGRES_PASSWORD` | `counter`, `counter` | `COUNT_REPO=postgres` |

#### Using a PyTorch model instead of TensorFlow Serving

`DETECTOR=torch` runs a PyTorch object detection model (SSDLite320 MobileNetV3 from torchvision,
trained on COCO) inside the app, so TensorFlow Serving does not need to be running. Only the count
database does:

Download the pretrained weights (about 14 MB) first. They are saved to `~/.cache/torch/hub/checkpoints/`
and checked against their published hash:

```bash
python -c "from torchvision.models.detection import SSDLite320_MobileNet_V3_Large_Weights as W; W.COCO_V1.get_state_dict(progress=True, check_hash=True); print('weights ready')"
```

Then start the app:

```bash
ENV=prod DETECTOR=torch COUNT_REPO=postgres python -m counter.entrypoints.webapp
```

If you skip the download step, the app downloads the weights on its first start instead.
The real-model test in `tests/adapters/test_object_detector.py` runs once the weights are downloaded and is skipped otherwise.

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

- Predictions are returned in the order the model produces them (highest score first for the bundled SSD MobileNet v2 model).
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

> [!TIP]
> If you face service connectivity issues on Windows, try replacing "localhost" with "127.0.0.1" globally

## Run the tests

```
pytest
```