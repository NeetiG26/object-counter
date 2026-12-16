"""Builds the use cases with the right adapters for the environment.

ENV=dev (default) uses fakes and needs no external services.
ENV=prod uses TensorFlow Serving and the database chosen with COUNT_REPO.
In prod, DETECTOR picks the model: tfs (default) or torch.
"""
import os

from psycopg.conninfo import make_conninfo

from counter.adapters.count_repo import CountMongoDBRepo, CountInMemoryRepo, CountPostgresRepo
from counter.adapters.object_detector import TFSObjectDetector, FakeObjectDetector, TorchObjectDetector
from counter.domain.actions import CountDetectedObjects, ListValidPredictions, GetCounts
from counter.domain.ports import ObjectCountRepo, ObjectDetector


def dev_object_detector() -> ObjectDetector:
    return FakeObjectDetector()


def prod_object_detector() -> ObjectDetector:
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


def get_object_detector() -> ObjectDetector:
    env = os.environ.get('ENV', 'dev')
    # Calls dev_object_detector or prod_object_detector, based on ENV.
    object_detector_fn = f"{env}_object_detector"
    return globals()[object_detector_fn]()

def get_count_repo() -> ObjectCountRepo:
    env = os.environ.get('ENV', 'dev')
    if env == 'dev':
        return CountInMemoryRepo()
    if env == 'prod':
        return _prod_count_repo()
    raise ValueError(f"Unknown env '{env}'. Expected 'prod' or 'dev'.")
    

def get_count_action(object_detector: ObjectDetector, count_repo: ObjectCountRepo) -> CountDetectedObjects:
    return CountDetectedObjects(object_detector, count_repo)


def get_existing_count_action(count_repo: ObjectCountRepo) -> GetCounts:
    return GetCounts(count_repo)

# def dev_count_action(object_detector: ObjectDetector, count_repo) -> CountDetectedObjects:
#     return CountDetectedObjects(object_detector, count_repo)


# def prod_count_action(object_detector: ObjectDetector, count_repo) -> CountDetectedObjects:
#     return CountDetectedObjects(object_detector, count_repo)


# def dev_existing_count_action(count_repo) -> GetCounts:
#     return GetCounts(count_repo)


# def prod_existing_count_action(count_repo) -> GetCounts:
#     return GetCounts(count_repo)


# def get_count_action(object_detector: ObjectDetector) -> CountDetectedObjects:
#     env = os.environ.get('ENV', 'dev')
#     # Calls dev_count_action or prod_count_action, based on ENV.
#     count_action_fn = f"{env}"
#     return globals()[count_action_fn](object_detector)

# def get_existing_count_action() -> GetCounts:
#     env = os.environ.get('ENV', 'dev')
#     # Calls dev_count_action or prod_count_action, based on ENV.
#     existin_count_action_fn = f"{env}"
#     return globals()[existin_count_action_fn]()


def get_predictions_action(object_detector: ObjectDetector) -> ListValidPredictions:
    # Same in dev and prod: only the detector differs, and it is passed in.
    return ListValidPredictions(object_detector)
