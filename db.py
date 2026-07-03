# db.py
import os
import psycopg2
import psycopg2.extras
import psycopg2.pool

DATABASE_URL = os.environ.get("DATABASE_URL")

# Capped at 5 connections so this process can never exhaust the free-tier
# Postgres connection limit, even if a call site forgets to close a conn.
# Threaded variant because bulk sends run in a background thread
# (see confirm_bulk in inbox_app.py) concurrently with request handling.
_pool = psycopg2.pool.ThreadedConnectionPool(
    1, 5, dsn=DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor
)


class ConnWrapper:
    """Thin wrapper so call sites can keep using conn.execute(...)/conn.commit() like sqlite3.

    Use as a context manager (`with get_db() as conn:`) so the connection is
    always returned to the pool, even if a query raises.
    """

    def __init__(self, conn):
        self._conn = conn

    def execute(self, query, params=None):
        cur = self._conn.cursor()
        # psycopg2 runs %-style substitution whenever params is passed, even
        # an empty tuple - which breaks queries with a literal % (e.g. a
        # LIKE 'SYSTEM%' pattern) that have no real placeholders.
        if params:
            cur.execute(query, params)
        else:
            cur.execute(query)
        return cur

    def commit(self):
        self._conn.commit()

    def close(self):
        # Reused connections must go back to the pool clean, otherwise a
        # failed query (e.g. IntegrityError) leaves the next borrower stuck
        # in an aborted transaction.
        self._conn.rollback()
        _pool.putconn(self._conn)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()


def get_db():
    conn = _pool.getconn()
    return ConnWrapper(conn)
