import os

from psycopg.conninfo import make_conninfo

from counter.adapters.count_repo import CountMongoDBRepo, CountInMemoryRepo, CountPostgresRepo
from counter.adapters.object_detector import TFSObjectDetector, FakeObjectDetector
from counter.domain.actions import CountDetectedObjects, ListValidPredictions
from counter.domain.ports import ObjectCountRepo


def dev_count_action() -> CountDetectedObjects:
    return CountDetectedObjects(FakeObjectDetector(), CountInMemoryRepo())


def prod_count_action() -> CountDetectedObjects:
    tfs_host = os.environ.get('TFS_HOST', 'localhost')
    tfs_port = os.environ.get('TFS_PORT', 8501)
    model_name = os.environ.get('MODEL_NAME', 'ssd_mobilenet_v2')
    return CountDetectedObjects(TFSObjectDetector(tfs_host, tfs_port, model_name),
                                _prod_count_repo())


def _prod_count_repo() -> ObjectCountRepo:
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
    count_action_fn = f"{env}_count_action"
    return globals()[count_action_fn]()


def dev_predictions_action() -> ListValidPredictions:
    return ListValidPredictions(FakeObjectDetector())


def prod_predictions_action() -> ListValidPredictions:
    tfs_host = os.environ.get('TFS_HOST', 'localhost')
    tfs_port = os.environ.get('TFS_PORT', 8501)
    model_name = os.environ.get('MODEL_NAME', 'ssd_mobilenet_v2')
    return ListValidPredictions(TFSObjectDetector(tfs_host, tfs_port, model_name))


def get_predictions_action() -> ListValidPredictions:
    env = os.environ.get('ENV', 'dev')
    predictions_action_fn = f"{env}_predictions_action"
    return globals()[predictions_action_fn]()
