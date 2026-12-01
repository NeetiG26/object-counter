"""Builds the use cases with the right adapters for the environment.

ENV=dev (default) uses fakes and needs no external services.
ENV=prod uses TensorFlow Serving and the database chosen with COUNT_REPO.
In prod, DETECTOR picks the model: tfs (default) or torch.
"""
import os

from psycopg.conninfo import make_conninfo

from counter.adapters.count_repo import CountMongoDBRepo, CountInMemoryRepo, CountPostgresRepo
from counter.adapters.object_detector import TFSObjectDetector, FakeObjectDetector, TorchObjectDetector
from counter.domain.actions import CountDetectedObjects, ListValidPredictions
from counter.domain.ports import ObjectCountRepo, ObjectDetector


def dev_count_action() -> CountDetectedObjects:
    return CountDetectedObjects(FakeObjectDetector(), CountInMemoryRepo())


def prod_count_action() -> CountDetectedObjects:
    return CountDetectedObjects(_prod_object_detector(), _prod_count_repo())


def _prod_object_detector() -> ObjectDetector:
    # DETECTOR picks the model: tfs (TensorFlow Serving, default) or torch (in-process PyTorch).
    detector = os.environ.get('DETECTOR', 'tfs')
    if detector == 'tfs':
        return _tfs_object_detector()
    if detector == 'torch':
        return TorchObjectDetector()
    raise ValueError(f"Unknown DETECTOR '{detector}'. Expected 'tfs' or 'torch'.")


def _tfs_object_detector() -> TFSObjectDetector:
    tfs_host = os.environ.get('TFS_HOST', 'localhost')
    tfs_port = os.environ.get('TFS_PORT', 8501)
    model_name = os.environ.get('MODEL_NAME', 'ssd_mobilenet_v2')
    return TFSObjectDetector(tfs_host, tfs_port, model_name)


def _prod_count_repo() -> ObjectCountRepo:
    # COUNT_REPO picks where the counts are stored: mongo (default) or postgres.
    count_repo = os.environ.get('COUNT_REPO', 'mongo')
    if count_repo == 'mongo':
        return _mongo_count_repo()
    if count_repo == 'postgres':
        return _postgres_count_repo()
    raise ValueError(f"Unknown COUNT_REPO '{count_repo}'. Expected 'mongo' or 'postgres'.")


def _mongo_count_repo() -> CountMongoDBRepo:
    mongo_host = os.environ.get('MONGO_HOST', 'localhost')
    mongo_port = os.environ.get('MONGO_PORT', 27017)
    mongo_db = os.environ.get('MONGO_DB', 'prod_counter')
    return CountMongoDBRepo(host=mongo_host, port=mongo_port, database=mongo_db)


def _postgres_count_repo() -> CountPostgresRepo:
    conninfo = make_conninfo(
        host=os.environ.get('POSTGRES_HOST', 'localhost'),
        port=os.environ.get('POSTGRES_PORT', '5432'),
        dbname=os.environ.get('POSTGRES_DB', 'counter'),
        user=os.environ.get('POSTGRES_USER', 'counter'),
        password=os.environ.get('POSTGRES_PASSWORD', 'counter'),
    )
    return CountPostgresRepo(conninfo)


def get_count_action() -> CountDetectedObjects:
    env = os.environ.get('ENV', 'dev')
    # Calls dev_count_action or prod_count_action, based on ENV.
    count_action_fn = f"{env}_count_action"
    return globals()[count_action_fn]()


def dev_predictions_action() -> ListValidPredictions:
    return ListValidPredictions(FakeObjectDetector())


def prod_predictions_action() -> ListValidPredictions:
    return ListValidPredictions(_prod_object_detector())


def get_predictions_action() -> ListValidPredictions:
    env = os.environ.get('ENV', 'dev')
    # Calls dev_predictions_action or prod_predictions_action, based on ENV.
    predictions_action_fn = f"{env}_predictions_action"
    return globals()[predictions_action_fn]()
