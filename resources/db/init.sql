-- Schema for the PostgreSQL ObjectCountRepo adapter (CountPostgresRepo in counter/adapters/count_repo.py).
-- The official postgres Docker image runs this file automatically the first time
-- the container starts with an empty data directory (/docker-entrypoint-initdb.d/).

CREATE TABLE IF NOT EXISTS object_counts (
    object_class TEXT   PRIMARY KEY,                       -- one row per class, enforced by the database
    count        BIGINT NOT NULL DEFAULT 0 CHECK (count >= 0)
);
