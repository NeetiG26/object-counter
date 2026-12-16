import atexit
from typing import List, Optional

from psycopg_pool import ConnectionPool
from pymongo import MongoClient

from counter.domain.models import ObjectCount
from counter.domain.ports import ObjectCountRepo


class CountInMemoryRepo(ObjectCountRepo):
    """Keeps the totals in a dict. Used in dev mode and tests; lost when the app stops."""

    def __init__(self):
        self.store = dict()  # class name -> ObjectCount

    def read_values(self, object_classes: List[str] = None) -> List[ObjectCount]:
        if object_classes is None:
            return list(self.store.values())

        # return [self.store.get(object_class) for object_class in object_classes]
        return [self.store[object_class] for object_class in object_classes if object_class in self.store]

    def update_values(self, new_values: List[ObjectCount]):
        for new_object_count in new_values:
            key = new_object_count.object_class
            try:
                stored_object_count = self.store[key]
                self.store[key] = ObjectCount(key, stored_object_count.count + new_object_count.count)
            except KeyError:
                self.store[key] = ObjectCount(key, new_object_count.count)


class CountMongoDBRepo(ObjectCountRepo):
    """Stores the totals in MongoDB, one document per class."""

    def __init__(self, host, port, database):
        self.__host = host
        self.__port = port
        self.__database = database

    def __get_counter_col(self):
        client = MongoClient(self.__host, self.__port)
        db = client[self.__database]
        counter_col = db.counter
        return counter_col

    def read_values(self, object_classes: List[str] = None) -> List[ObjectCount]:
        counter_col = self.__get_counter_col()
        query = {"object_class": {"$in": object_classes}} if object_classes else None
        counters = counter_col.find(query)
        object_counts = []
        for counter in counters:
            object_counts.append(ObjectCount(counter['object_class'], counter['count']))
        return object_counts

    def update_values(self, new_values: List[ObjectCount]):
        counter_col = self.__get_counter_col()
        for value in new_values:
            # $inc adds to the count atomically; upsert creates the document if it is missing.
            counter_col.update_one({'object_class': value.object_class}, {'$inc': {'count': value.count}}, upsert=True)

    def health_check(self):
        try:
            client = MongoClient(self.__host, self.__port, serverSelectionTimeoutMS=2000)
            client.admin.command("ping")
            return True
        except Exception:
            return False



# Insert a new class, or add to its existing count, in one atomic statement.
# EXCLUDED refers to the row we tried to insert.
UPSERT_COUNT_SQL = """
    INSERT INTO object_counts (object_class, count)
    VALUES (%s, %s)
    ON CONFLICT (object_class)
    DO UPDATE SET count = object_counts.count + EXCLUDED.count
"""

SELECT_COUNTS_SQL = "SELECT object_class, count FROM object_counts"


class CountPostgresRepo(ObjectCountRepo):
    """Stores the running total of detected objects per class in PostgreSQL.

    Expects the `object_counts` table from `resources/db/init.sql`.
    """

    def __init__(self, conninfo: str, min_pool_size: int = 1, max_pool_size: int = 5):
        # Created once and reused: opening a database connection is expensive,
        # and the pool caps how many connections this process can open.
        self.__pool = ConnectionPool(conninfo, min_size=min_pool_size, max_size=max_pool_size, open=True)
        # Close the pool cleanly when the process exits, instead of leaving it to the
        # garbage collector during interpreter shutdown (which fails to stop its threads).
        atexit.register(self.close)

    def read_values(self, object_classes: Optional[List[str]] = None) -> List[ObjectCount]:
        query = SELECT_COUNTS_SQL
        params = ()
        if object_classes:
            query += " WHERE object_class = ANY(%s)"
            params = (object_classes,)
        query += " ORDER BY object_class"

        with self.__pool.connection() as connection:
            rows = connection.execute(query, params).fetchall()
        return [ObjectCount(object_class, count) for object_class, count in rows]

    def update_values(self, new_values: List[ObjectCount]):
        # Sorting gives every transaction the same row-locking order,
        # which prevents deadlocks between concurrent requests.
        rows = [(value.object_class, value.count)
                for value in sorted(new_values, key=lambda value: value.object_class)]
        if not rows:
            return

        # One transaction per call: committed when the block exits normally,
        # rolled back if any statement fails.
        with self.__pool.connection() as connection:
            with connection.cursor() as cursor:
                cursor.executemany(UPSERT_COUNT_SQL, rows)

    def health_check(self):
        try:
            with self.__pool.connection(timeout=2) as connection:
                connection.execute('SELECT 1')
            return True
        except Exception:
            return False

    def close(self):
        """Close all pooled connections."""
        self.__pool.close()
